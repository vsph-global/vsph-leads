import json
from pathlib import Path

from fastapi.testclient import TestClient
from vsph_leads.app import create_app
from vsph_leads.db import initialize
from vsph_leads.cli import main

SEED = json.loads((Path(__file__).parent / 'contracts/seed.json').read_text())
BASE = 'http://127.0.0.1:8765'


def test_roundtrip(tmp_path, capsys):
    db = tmp_path / 'seed.sqlite3'
    initialize(db)
    seed = tmp_path / 'seed.json'
    seed.write_text(json.dumps(SEED), encoding='utf-8')
    assert main(['--db', str(db), 'import-seed', str(seed)]) == 0
    created = json.loads(capsys.readouterr().out)
    assert created['created'] is True
    business = created['business']
    assert business['website_status'] == 'candidate_unverified'
    assert business['identity_status'] == 'unresolved'
    assert business['industry'] is None
    expected = json.loads((Path(__file__).parent / 'contracts/import-result.json').read_text())
    from datetime import datetime
    assert datetime.fromisoformat(business['evidence'][0]['observed_at']).utcoffset().total_seconds() == 0
    normalized = json.loads(json.dumps(created))
    normalized['business']['evidence'][0]['observed_at'] = expected['business']['evidence'][0]['observed_at']
    assert normalized == expected
    with TestClient(create_app(db), base_url=BASE) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        duplicate = client.post('/api/companies/import', json=SEED, headers=headers)
        assert duplicate.status_code == 200
        assert duplicate.json() == {'created': False, 'business': business}
        assert client.get('/api/companies', params={'q': 'aster'}).json()['items'] == [business]
        assert client.get('/api/companies/' + business['id']).json() == business
        assert client.get('/api/companies', params={'q': 'absent'}).json()['total'] == 0
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.get('/api/companies/' + business['id']).json() == business


def test_security_and_invalid(tmp_path):
    db = tmp_path / 'seed.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        assert client.get('/api/companies', headers={'Host': 'evil.test'}).status_code == 403
        assert client.get('/api/session', headers={'Origin': 'https://evil.test'}).status_code == 403
        assert client.post('/api/companies/import', json=SEED).status_code == 403
        assert client.post('/api/companies/import', json=SEED, headers={**headers, 'X-CSRF-Token': 'bad'}).status_code == 403
        assert client.post('/api/companies/import', json=SEED, headers=[('Origin', BASE), ('X-CSRF-Token', b'\xff')]).status_code == 403
        assert client.post('/api/companies/import', json=SEED, headers={**headers, 'Origin': 'https://evil.test'}).status_code == 403
        assert client.post('/api/companies/import', json={}, headers=headers).status_code == 422
        assert client.post('/api/companies/import', json={**SEED, 'website_url': 'https://real.example.com'}, headers=headers).status_code == 422
        assert client.get('/api/companies').json()['total'] == 0
        assert client.get('/api/companies/missing').status_code == 404


def test_api_create_and_distinct_seeds(tmp_path):
    db = tmp_path / 'seed.sqlite3'
    initialize(db)
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        first = client.post('/api/companies/import', json={'business_name': 'Example A'}, headers=headers).json()
        assert first['created'] is True
        assert first['business']['website_url'] is None
        assert first['business']['website_status'] == 'not_discovered'
        second = client.post('/api/companies/import', json={'business_name': 'Example A', 'city': 'Another City'}, headers=headers).json()
        assert second['business']['id'] != first['business']['id']
        assert client.get('/api/companies', params={'q': '%'}).json()['total'] == 0
        assert client.get('/api/companies', params={'limit': 101}).status_code == 422
        assert client.get('/api/companies', params={'limit': 1}).json()['total'] == 2
        assert client.post('/api/companies/import', json={**SEED, 'surprise': True}, headers=headers).status_code == 422
        assert client.post('/api/companies/import', json={'business_name': '   '}, headers=headers).status_code == 422
        assert client.post('/api/companies/import', json={'business_name': 'X' * 17000}, headers=headers).status_code == 413
        assert client.get('/api/companies').json()['total'] == 2
