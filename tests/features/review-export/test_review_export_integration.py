"""Real application synthetic workflow through the registered export endpoints."""
import csv
import io
import json

from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:8765'


def test_actual_synthetic_application_export(tmp_path):
    db=tmp_path/'real-export.sqlite3'
    initialize(db)
    app=create_app(db)
    with TestClient(app,base_url=BASE) as client:
        headers={'Origin':BASE,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
        def post(path,body):
            r=client.post(path,json=body,headers=headers)
            assert r.status_code in (200,201), r.text
            return r.json()
        seed=json.loads((ROOT/'tests/contracts/seed.json').read_text())
        company=post('/api/companies/import',seed)['business']
        cid=company['id']; path='/api/companies/'+cid
        http=post(path+'/audits',{'confirmed':True,'request_id':'export-broken','fixture':'broken'})
        # Direct use of the accepted fixture-only ContactService avoids any model/run orchestration.
        from vsph_leads.contact_research.contracts import ContactRequest
        app.state.contacts.run(cid,ContactRequest(confirmed=True,request_id='export-contact',scenario='positive'))
        op=post(path+'/opportunities',{'confirmed':True,'http_audit_id':http['id']})
        assert op['outcome']=='qualified'
        review_path=path+'/opportunities/'+op['id']+'/review'
        post(review_path,{'disposition':'approved','reason':'Synthetic fixture acceptance','operator':'fixture-operator'})
        post(review_path,{'disposition':'saved','operator':'fixture-operator'})
        other=post('/api/companies/import',{'business_name':'Fictional unknown export example'})['business']
        unknown=post('/api/companies/'+other['id']+'/opportunities',{'confirmed':True})
        request={'selection_mode':'selected','opportunity_ids':[op['id'],unknown['id']],'format':'csv'}
        assert client.post('/api/exports/preview',json=request).status_code==403
        preview=post('/api/exports/preview',request)
        assert preview['selection']['count']==2
        assert preview['records'][0]['review']['disposition']=='approved'
        assert preview['records'][0]['review']['saved'] is True
        assert preview['records'][1]['review']['disposition']=='pending'
        assert all(r['contacts'] is None for r in preview['records'])
        def generate(spec,p,contacts=False):
            return client.post('/api/exports/generate',headers=headers,json={
                'request':spec,'preview_digest':p['preview_digest'],'confirmed':True,'contacts_confirmed':contacts})
        result=generate(request,preview)
        assert result.status_code==200 and result.headers['content-disposition']=='attachment; filename="vsph-opportunities.csv"'
        csv_path=tmp_path/'synthetic-opportunities.csv'; csv_path.write_bytes(result.content)
        rows=list(csv.DictReader(io.StringIO(csv_path.read_text(encoding='utf-8-sig'))))
        assert [r['opportunity_id'] for r in rows]==request['opportunity_ids']
        assert rows[0]['human_review']=='approved' and rows[1]['human_review']=='pending'
        request.update(format='json',include_contacts=True)
        preview=post('/api/exports/preview',request)
        assert generate(request,preview).status_code==422
        result=generate(request,preview,True); assert result.status_code==200
        json_path=tmp_path/'synthetic-opportunities.json'; json_path.write_bytes(result.content)
        document=json.loads(json_path.read_bytes())
        assert document['records']==preview['records']
        assert any(c['kind']=='channel' for c in document['records'][0]['contacts'])
        assert not document['records'][1]['contacts']
        assert document['records'][0]['assessment_id']==op['assessment_id']
        assert all(e['company_id']==cid for e in document['records'][0]['evidence'])
        post(review_path,{'disposition':'unsaved','operator':'fixture-operator'})
        assert generate(request,preview,True).status_code==409
        updated=post('/api/exports/preview',request)
        assert updated['records'][0]['review']['disposition']=='approved'
        assert updated['records'][0]['review']['saved'] is False


def test_registered_cli_exports_same_records_and_refuses_overwrite(tmp_path, capsys):
    from vsph_leads.cli import main
    db = tmp_path / 'cli-export.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        company = client.post('/api/companies/import', json={'business_name': 'Synthetic CLI example'}, headers=headers).json()['business']
        opportunity = client.post('/api/companies/'+company['id']+'/opportunities', json={'confirmed': True}, headers=headers).json()
        spec = {'selection_mode': 'selected', 'opportunity_ids': [opportunity['id']], 'format': 'json'}
        preview = client.post('/api/exports/preview', json=spec, headers=headers).json()
    args = ['--db', str(db), 'export', '--opportunity-id', opportunity['id'], '--format', 'json']
    assert main(args + ['--preview']) == 0
    cli_preview = json.loads(capsys.readouterr().out)
    assert cli_preview['preview_digest'] == preview['preview_digest']
    output = tmp_path / 'result.json'
    generation = args + ['--confirm', '--preview-digest', cli_preview['preview_digest'], '--output', str(output)]
    assert main(generation) == 0
    saved = output.read_bytes()
    assert json.loads(saved)['records'] == preview['records']
    assert main(generation) == 1
    assert output.read_bytes() == saved
