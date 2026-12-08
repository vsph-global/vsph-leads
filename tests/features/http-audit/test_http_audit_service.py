import json
import sqlite3
from contextlib import closing
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
import pytest

from vsph_leads.app import create_app
from vsph_leads.cli import main
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService, FIXTURE_COMPANY

BASE='http://127.0.0.1:8765'
SEED=json.loads((ROOT/'tests/contracts/seed.json').read_text())

def headers(client):
    return {'Origin':BASE,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}

def test_api_cli_history_scope_and_retry(tmp_path,capsys):
    db=tmp_path/'audit.db'
    initialize(db)
    with TestClient(create_app(db),base_url=BASE) as client:
        h=headers(client)
        company=client.post('/api/companies/import',json=SEED,headers=h).json()['business']
        assert company['id']==FIXTURE_COMPANY and company['website_status']=='candidate_unverified'
        path='/api/companies/'+company['id']+'/audits'
        page=client.get(path).json()
        assert page['eligibility']['status']=='supported_fixture' and page['total']==0
        request={'confirmed':True,'request_id':'example-1','fixture':'healthy'}
        assert client.post(path,json=request).status_code==403
        assert client.post(path,json=request,headers={**h,'Host':'evil.test'}).status_code==403
        assert client.post(path,json={**request,'confirmed':False},headers=h).status_code==409
        assert client.post(path,json={**request,'request_limit':13},headers=h).status_code==422
        r=client.post(path,json=request,headers=h)
        assert r.status_code==200,r.text
        audit=r.json()
        assert audit['status']=='completed' and audit['requests_used']==3 and audit['measured_checks']==6
        assert len(audit['observations'])==15 and all(o['company_id']==company['id'] for o in audit['observations'])
        assert client.post(path,json=request,headers=h).json()==audit
        assert client.post(path,json={**request,'fixture':'blocked'},headers=h).status_code==409
        assert client.get(path).json()['items']==[audit]
        e=audit['observations'][0]
        suffix='/'+audit['id']+'/evidence/'+e['evidence_id']
        assert client.get(path+suffix).json()==e
        other=client.post('/api/companies/import',json={'business_name':'Unresolved','website_url':SEED['website_url']},headers=h).json()['business']
        other_path='/api/companies/'+other['id']+'/audits'
        assert client.get(other_path).json()['eligibility']['status']=='candidate_unverified'
        assert client.get(other_path+suffix).status_code==404
        assert client.post(other_path,json=request,headers=h).status_code==409
        missing=client.post('/api/companies/import',json={'business_name':'Missing'},headers=h).json()['business']
        assert client.get('/api/companies/'+missing['id']+'/audits').json()['eligibility']['status']=='missing_website'
        for query in ('forge','forge refresh'):
            result=client.post('/api/companies/discover',json={'source_id':'synthetic_directory_v1','query':query,'confirmed':True},headers=h)
            assert result.status_code==200
        recorded=json.loads((ROOT/'tests/features/discovery/fixtures/recorded-company.json').read_text())['id']
        assert client.get('/api/companies/'+recorded+'/audits').json()['eligibility']['status']=='conflicting_website'
        assert client.get('/api/companies/missing/audits').status_code==404
        assert client.get(path,params={'limit':21}).status_code==422
        blocked=client.post(path,json={**request,'request_id':'example-2','fixture':'blocked'},headers=h).json()
        assert blocked['status']=='blocked' and all(o['status']!='finding' for o in blocked['observations'])
        assert client.get(path,params={'limit':1}).json()['items']==[blocked]
        assert client.get(path,params={'limit':1,'offset':1}).json()['items']==[audit]
    assert main(['--db',str(db),'audit-recorded',company['id'],'--confirm','--request-id','example-1'])==0
    assert json.loads(capsys.readouterr().out)==audit
    assert main(['--db',str(db),'audit-evidence',company['id'],audit['id'],e['evidence_id']])==0
    assert json.loads(capsys.readouterr().out)==e
    with TestClient(create_app(db),base_url=BASE) as client:
        assert client.get(path).json()['total']==2

def test_migration_rollback_retry_backup_restore(tmp_path):
    db=tmp_path/'upgrade.db'
    engine=engine_for(db)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            cfg=Config(str(ROOT/'alembic.ini'))
            cfg.set_main_option('script_location',str(ROOT/'migrations').replace('%','%%'))
            cfg.attributes['connection']=conn
            command.upgrade(cfg,'0002_source_discovery')
            conn.commit()
        old=DiscoveryService(engine).import_seed(Seed.model_validate(SEED)).business
    finally: engine.dispose()
    initialize(db)
    engine=engine_for(db)
    try:
        discovery=DiscoveryService(engine)
        assert discovery.get(old.id)==old
        audit=AuditService(engine,discovery)
        spec=AuditRequest(request_id='rollback',confirmed=True)
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE TRIGGER reject_audit_evidence BEFORE INSERT ON http_audit_evidence BEGIN SELECT RAISE(ABORT, 'fixture failure'); END")
        with pytest.raises(IntegrityError,match='fixture failure'): audit.run(old.id,spec)
        assert audit.history(old.id).total==0
        with engine.begin() as conn: conn.exec_driver_sql('DROP TRIGGER reject_audit_evidence')
        result=audit.run(old.id,spec)
        assert audit.run(old.id,spec)==result
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.exec_driver_sql("INSERT INTO http_audit_evidence VALUES ('foreign',?,?,999,'{}')",(result.id,'other-company'))
    finally: engine.dispose()
    backup=tmp_path/'backup.db'
    restored=tmp_path/'restored.db'
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst: src.backup(dst)
    with closing(sqlite3.connect(backup)) as src, closing(sqlite3.connect(restored)) as dst: src.backup(dst)
    initialize(restored)
    with closing(sqlite3.connect(restored)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert conn.execute('SELECT version_num FROM alembic_version').fetchone()==('0006_contact_research',)
    engine=engine_for(restored)
    try:
        audit=AuditService(engine,DiscoveryService(engine))
        assert audit.history(old.id).items==[result]
        assert audit.get_evidence(old.id,result.id,result.observations[0].evidence_id)==result.observations[0]
    finally: engine.dispose()
