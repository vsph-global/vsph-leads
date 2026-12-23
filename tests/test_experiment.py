from fastapi.testclient import TestClient
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'


def make_client(tmp_path):
    db = tmp_path / 'experiment.sqlite3'
    initialize(db)
    return TestClient(create_app(db), base_url=BASE)


def test_experiment_bookmark_opens_new_runtime(tmp_path):
    with make_client(tmp_path) as client:
        page = client.get('/experiment', follow_redirects=False)
        assert page.status_code == 307
        assert page.headers['location'] == '/experiment/agent'


def test_legacy_backend_retired_with_csrf_and_origin_preserved(tmp_path):
    with make_client(tmp_path) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        body = {'query': 'dental clinics in mumbai', 'provider': 'groq'}
        path = '/experiment/api/search'
        assert client.post(path, json=body).status_code == 403
        assert client.post(path, json=body, headers={**headers, 'Origin': 'https://other.test'}).status_code == 403
        assert client.post(path, json=body, headers={**headers, 'X-CSRF-Token': 'bad'}).status_code == 403
        retired = client.post(path, json=body, headers=headers)
        assert retired.status_code == 410
        assert retired.json()['error']['code'] == 'legacy_discovery_retired'
