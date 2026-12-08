import json
from datetime import datetime
from pathlib import Path
from fastapi.testclient import TestClient
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE='http://127.0.0.1:8765'
SEED=json.loads((Path(__file__).resolve().parents[2]/'contracts/seed.json').read_text())
ID='8cfa50e0-19b8-518d-90f4-930801a7d103'
EID='280d681a-4a57-56da-8b3b-d39324e9b8c1'

def test_seed_detail_persistence(tmp_path):
    db=tmp_path/'isolated.sqlite3'
    initialize(db)
    with TestClient(create_app(db),base_url=BASE) as c:
        h={'Origin':BASE,'X-CSRF-Token':c.get('/api/session').json()['csrf_token']}
        seed=c.post('/api/companies/import',json=SEED,headers=h).json()['business']
        assert seed['id']==ID
        assert seed['evidence'][0]['id']==EID
        assert seed['evidence'][0]['company_id']==ID
        assert seed['evidence'][0]['attribution']=='Synthetic operator fixture'
        assert datetime.fromisoformat(seed['evidence'][0]['observed_at']).utcoffset().total_seconds()==0
        assert seed['industry'] is None and seed['website_status']=='candidate_unverified' and seed['identity_status']=='unresolved'
        assert c.get('/api/companies',params={'q':'Aster'}).json()['items']==[seed]
        assert c.get('/api/companies/'+ID).json()==seed
        other=c.post('/api/companies/import',json={'business_name':'Another fictional company'},headers=h).json()['business']
        assert other['id']!=ID and other['website_status']=='not_discovered'
        assert c.get('/api/companies/'+other['id']).json()['evidence'][0]['company_id']==other['id']
        assert c.get('/api/companies/'+ID).json()==seed
        assert c.get('/api/companies/malformed').status_code==404
        assert c.get('/api/companies/00000000-0000-0000-0000-000000000000').status_code==404
        assert c.get('/api/companies/'+ID,headers={'Host':'evil.test'}).status_code==403
    with TestClient(create_app(db),base_url=BASE) as c:
        assert c.get('/api/companies/'+ID).json()==seed
        assert c.get('/api/companies',params={'q':'missing'}).json()['items']==[]

def test_recorded_detail_preserves_observations_and_restart(tmp_path):
    db = tmp_path / 'recorded-profile.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as c:
        h = {'Origin': BASE, 'X-CSRF-Token': c.get('/api/session').json()['csrf_token']}
        body = {'source_id': 'synthetic_directory_v1', 'query': 'forge', 'confirmed': True}
        response = c.post('/api/companies/discover', json=body, headers=h)
        assert response.status_code == 200
        ids = response.json()['company_ids']
        assert len(ids) == 2
        expected = json.loads((Path(__file__).resolve().parents[1] / 'discovery/fixtures/recorded-company.json').read_text())
        assert expected['id'] in ids
        detail = c.get('/api/companies/' + expected['id']).json()
        assert detail == expected
        assert all(o['company_id'] == detail['id'] for o in detail['source_details']['observations'])
        refreshed = c.post('/api/companies/discover', json={**body, 'query': 'forge refresh'}, headers=h)
        assert refreshed.status_code == 200
        updated = c.get('/api/companies/' + expected['id']).json()
        assert updated['source_details']['website_resolution'] == 'ambiguous'
        assert updated['source_details']['identity_resolution'] == 'source_linked'
        assert len(updated['source_details']['observations']) > 2
        assert set(o['id'] for o in detail['source_details']['observations']) <= set(o['id'] for o in updated['source_details']['observations'])
    with TestClient(create_app(db), base_url=BASE) as c:
        assert c.get('/api/companies/' + expected['id']).json() == updated
