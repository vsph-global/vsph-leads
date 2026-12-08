import hashlib
import json
import shutil
import sqlite3
import struct
from contextlib import closing

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from vsph_leads.app import create_app
from vsph_leads.cli import main
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService, FIXTURE_COMPANY
from vsph_leads.browser_audit.contracts import BrowserRequest
from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.browser_audit.artifacts import Artifacts

BASE='http://127.0.0.1:8765'
SEED=json.loads((ROOT/'tests/contracts/seed.json').read_text())
PATH='/api/companies/'+FIXTURE_COMPANY+'/browser-audits'
HTTP='/api/companies/'+FIXTURE_COMPANY+'/audits'


def headers(client):
    return {'Origin':BASE,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}


def spec_for(a,request_id,fixture='healthy'):
    return {'confirmed':True,'request_id':request_id,'fixture':fixture,'http_audit_id':a['id'],
            'http_evidence_id':next(o['evidence_id'] for o in a['observations'] if o['check_id']=='A-01')}


def test_public_api_cli_and_restore(tmp_path,monkeypatch,capsys):
    db=tmp_path/'audit.db'
    initialize(db)
    with TestClient(create_app(db),base_url=BASE) as client:
        h=headers(client)
        assert client.post('/api/companies/import',json=SEED,headers=h).status_code==200
        assert client.get(PATH).json()['total']==0
        assert not Artifacts(db).root.exists()
        a=client.post(HTTP,json={'confirmed':True,'request_id':'http-1','fixture':'healthy'},headers=h).json()
        spec=spec_for(a,'browser-1','overflow')
        assert client.post(PATH,json=spec).status_code==403
        assert client.post(PATH,json=spec,headers={**h,'Host':'evil.test'}).status_code==403
        assert client.post(PATH,json=spec,headers={**h,'Origin':'http://evil.test'}).status_code==403
        assert client.post(PATH,json={**spec,'confirmed':False},headers=h).status_code==409
        assert client.post(PATH,json={**spec,'target':'http://127.0.0.1/'},headers=h).status_code==422
        other=client.post('/api/companies/import',json={'business_name':'Other','website_url':SEED['website_url']},headers=h).json()['business']
        other_path='/api/companies/'+other['id']+'/browser-audits'
        assert client.get(other_path).json()['eligibility']['status']=='candidate_unverified'
        assert client.post(other_path,json=spec,headers=h).status_code==409
        blocked=client.post(HTTP,json={'confirmed':True,'request_id':'http-blocked','fixture':'blocked'},headers=h).json()
        assert client.post(PATH,json=spec_for(blocked,'blocked'),headers=h).status_code==409
        assert client.post(PATH,json={**spec,'http_evidence_id':'not-found'},headers=h).status_code==404
        assert client.post(PATH,json={**spec,'http_evidence_id':next(o['evidence_id'] for o in a['observations'] if o['check_id']!='A-01')},headers=h).status_code==409
        r=client.post(PATH,json=spec,headers=h);assert r.status_code==200,r.text
        result=r.json()
        assert result['status']=='completed' and len(result['captures'])==2,result
        for c in result['captures']:
            m,artifact=c['measurement'],c['artifact']
            url=PATH+'/'+result['id']+'/artifacts/'+artifact['id']
            png=client.get(url)
            assert png.status_code==200 and png.headers['content-type']=='image/png'
            assert len(png.content)==artifact['byte_size'] and hashlib.sha256(png.content).hexdigest()==artifact['sha256']
            assert struct.unpack('>II',png.content[16:24])==(m['width'],m['height'])
            assert client.get(other_path+'/'+result['id']+'/artifacts/'+artifact['id']).status_code==404
            assert client.get(PATH+'/other/artifacts/'+artifact['id']).status_code==404
            for o in c['observations']:
                assert client.get(PATH+'/'+result['id']+'/evidence/'+o['evidence_id']).json()==o
                assert client.get(other_path+'/'+result['id']+'/evidence/'+o['evidence_id']).status_code==404
        mobile=next(c for c in result['captures'] if c['measurement']['viewport']=='mobile')
        assert next(o for o in mobile['observations'] if o['check_id']=='A-06')['status']=='finding'
        def forbidden(*args): raise AssertionError('Stored reads/replay executed Chromium')
        monkeypatch.setattr('vsph_leads.browser_audit.service.capture_bounded',forbidden)
        assert client.post(PATH,json=spec,headers=h).json()==result
        assert client.post(PATH,json={**spec,'fixture':'healthy'},headers=h).status_code==409
        assert client.get(PATH).json()['items']==[result]
        assert client.get(PATH,params={'limit':21}).status_code==422
        assert client.get(HTTP).json()['total']==2
        assert main(['--db',str(db),'browser-audit-history',FIXTURE_COMPANY])==0
        assert json.loads(capsys.readouterr().out)['items']==[result]
        assert main(['--db',str(db),'browser-audit',FIXTURE_COMPANY,a['id'],spec['http_evidence_id'],
                     '--confirm','--fixture','overflow','--request-id','browser-1'])==0
        assert json.loads(capsys.readouterr().out)==result
    backup=tmp_path/'backup.db'
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst: src.backup(dst)
    shutil.copytree(Artifacts(db).root,Artifacts(backup).root)
    initialize(backup)
    with TestClient(create_app(backup),base_url=BASE) as client:
        assert client.get(PATH).json()['items']==[result]
        artifact=result['captures'][0]['artifact']
        url=PATH+'/'+result['id']+'/artifacts/'+artifact['id']
        assert hashlib.sha256(client.get(url).content).hexdigest()==artifact['sha256']
        Artifacts(backup).path(artifact['id']).write_bytes(b'corrupt')
        assert client.get(url).status_code==404
    with closing(sqlite3.connect(backup)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()==('ok',)
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]


def test_additive_migration_and_transaction_cleanup(tmp_path):
    db=tmp_path/'upgrade.db'
    engine=engine_for(db)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            cfg=Config(str(ROOT/'alembic.ini'))
            cfg.set_main_option('script_location',str(ROOT/'migrations').replace('%','%%'))
            cfg.attributes['connection']=conn
            command.upgrade(cfg,'0003_http_audit');conn.commit()
        discovery=DiscoveryService(engine)
        company=discovery.import_seed(Seed.model_validate(SEED)).business
        old=AuditService(engine,discovery).run(company.id,AuditRequest(request_id='before',confirmed=True))
    finally: engine.dispose()
    initialize(db)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine);http=AuditService(engine,discovery)
        assert http.history(company.id).items==[old]
        service=BrowserAuditService(engine,discovery,http,db)
        spec=BrowserRequest.model_validate(spec_for(old.model_dump(mode='json'),'rollback'))
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE TRIGGER reject_browser_artifact BEFORE INSERT ON browser_artifacts BEGIN SELECT RAISE(ABORT, 'fixture failure'); END")
        with pytest.raises(IntegrityError,match='fixture failure'): service.run(company.id,spec)
        assert service.history(company.id).total==0
        assert not list(Artifacts(db).root.iterdir())
        with engine.begin() as conn: conn.exec_driver_sql('DROP TRIGGER reject_browser_artifact')
        result=service.run(company.id,spec)
        assert result.status=='completed' and len(result.captures)==2
        assert service.run(company.id,spec)==result
        assert len(list(Artifacts(db).root.glob('*.png')))==2
    finally: engine.dispose()
