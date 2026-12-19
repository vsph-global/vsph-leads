from fastapi.testclient import TestClient
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'


def make_client(tmp_path):
    db = tmp_path / 'experiment.sqlite3'
    initialize(db)
    return TestClient(create_app(db), base_url=BASE)


def test_experiment_assets_served_with_strict_csp(tmp_path):
    with make_client(tmp_path) as client:
        page = client.get('/experiment')
        assert page.status_code == 200
        assert '<script src="/experiment/app.js"></script>' in page.text
        assert '<link rel="stylesheet" href="/experiment/app.css">' in page.text
        assert '<style>' not in page.text
        csp = page.headers['content-security-policy']
        assert "script-src 'self'" in csp
        assert "style-src 'self'" in csp
        assert 'unsafe-inline' not in csp
        script = client.get('/experiment/app.js')
        assert script.status_code == 200
        assert 'X-CSRF-Token' in script.text
        assert client.get('/experiment/app.css').status_code == 200


def test_experiment_search_requires_csrf_and_origin(tmp_path, monkeypatch):
    monkeypatch.delenv('VSPH_GROQ_FREE_PLAN_CONFIRMED', raising=False)
    with make_client(tmp_path) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        body = {'query': 'dental clinics in mumbai', 'provider': 'groq'}
        assert client.post('/experiment/api/search', json=body).status_code == 403
        assert client.post('/experiment/api/search', json=body, headers={'Origin': 'https://evil.test'}).status_code == 403
        assert client.post('/experiment/api/search', json=body, headers={'Host': 'evil.test'}).status_code == 403
        assert client.post('/experiment/api/search', json=body, headers={**headers, 'X-CSRF-Token': 'bad'}).status_code == 403
        missing_plan = client.post('/experiment/api/search', json=body, headers=headers)
        assert missing_plan.status_code == 503
        assert missing_plan.json()['error']['code'] == 'groq_not_confirmed'


def test_experiment_search_validates_input(tmp_path):
    with make_client(tmp_path) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        assert client.post('/experiment/api/search', json={'query': 'ab', 'provider': 'groq'}, headers=headers).status_code == 400
        assert client.post('/experiment/api/search', json={'query': 'x' * 300, 'provider': 'groq'}, headers=headers).status_code == 400
        assert client.post('/experiment/api/search', json={'query': 'dental clinics', 'provider': 'unknown'}, headers=headers).status_code == 400
        assert client.post('/experiment/api/search', content=b'not json', headers={**headers, 'Content-Type': 'application/json'}).status_code == 400
