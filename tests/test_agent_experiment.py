"""Route, CSP, validation and evaluation tests for the experiment page (Phase 7)."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from vsph_leads.agent_runtime.contracts import Evidence
from vsph_leads.agent_runtime.evaluate import score_leads
from vsph_leads.agent_runtime.flow import FlowResult, Lead
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'
FIXTURE = json.loads((Path(__file__).parent.parent / 'prototypes/agent-runtime/eval-fixture.json').read_text())


def client(tmp_path):
    db = tmp_path / 'agent.sqlite3'
    initialize(db)
    return TestClient(create_app(db), base_url=BASE, client=('127.0.0.1', 54321))


def enable_runtime(monkeypatch):
    monkeypatch.setenv('VSPH_LIVE_DISCOVERY_LOCAL_ENABLED', '1')
    monkeypatch.setenv('VSPH_LIVE_DISCOVERY_EGRESS_ISOLATED', '1')
    monkeypatch.setenv('VSPH_GROQ_FREE_PLAN_CONFIRMED', '1')
    monkeypatch.setenv('GROQ_API_KEY', 'fixture-only')
    monkeypatch.setenv('GEMINI_API_KEY', 'fixture-only')


def test_experiment_cannot_run_without_provider_key(tmp_path, monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', '')
    with client(tmp_path) as c:
        token = c.get('/api/session').json()['csrf_token']
        r = c.post('/experiment/agent/api/search', json={'query': 'dental clinics', 'provider': 'gemini'},
                   headers={'Origin': BASE, 'X-CSRF-Token': token})
    assert r.status_code == 503


def test_experiment_page_assets_and_csp(tmp_path):
    with client(tmp_path) as c:
        page = c.get('/experiment/agent')
        assert page.status_code == 200
        assert 'text/html' in page.headers['content-type']
        assert 'Agent runtime experiment' in page.text
        assert '<script src="/experiment/agent/app.js">' in page.text
        assert '<script>' not in page.text
        assert "script-src 'self'" in page.headers['content-security-policy']
        assert c.get('/experiment/agent/app.js').status_code == 200
        assert c.get('/experiment/agent/app.css').status_code == 200


def test_experiment_api_requires_csrf_and_validates(tmp_path):
    with client(tmp_path) as c:
        token = c.get('/api/session').json()['csrf_token']
        headers = {'Origin': BASE, 'X-CSRF-Token': token}
        assert c.post('/experiment/agent/api/search', json={'query': 'dental clinics'}).status_code == 403
        bad = c.post('/experiment/agent/api/search', json={'query': 'x'}, headers=headers)
        assert bad.status_code == 422
        assert bad.json()['error']['code'] == 'invalid_input'
        unknown = c.post('/experiment/agent/api/search', json={'query': 'dental clinics', 'provider': 'nope'}, headers=headers)
        assert unknown.status_code == 422
        bad_mode = c.post('/experiment/agent/api/search', json={'query': 'dental clinics', 'mode': 'other'}, headers=headers)
        assert bad_mode.status_code == 422


def test_experiment_api_returns_flow_result(tmp_path, monkeypatch):
    enable_runtime(monkeypatch)
    now = '2026-12-17T00:00:00Z'
    fake = FlowResult(
        status='completed', provider='fake', model='fake-model', steps=2, tool_calls=1, elapsed_ms=5,
        leads=[Lead(name='Example Dental', website='https://example.test/a', source_url='https://example.test/a')],
        evidence=[Evidence(id='e1', tool='search_public', source_url='https://example.test/a', observed_at=now)],
    )

    class DummyProvider:
        model = 'fake-model'

    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider', lambda *a, **k: DummyProvider())
    monkeypatch.setattr('vsph_leads.agent_runtime.flow.run_discovery', lambda *a, **k: fake)

    with client(tmp_path) as c:
        token = c.get('/api/session').json()['csrf_token']
        response = c.post(
            '/experiment/agent/api/search',
            json={'query': 'dental clinics in mumbai', 'provider': 'gemini', 'mode': 'json'},
            headers={'Origin': BASE, 'X-CSRF-Token': token},
        )
    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'completed'
    assert body['leads'][0]['name'] == 'Example Dental'
    assert body['evidence'][0]['source_url'] == 'https://example.test/a'


def test_experiment_api_reports_provider_error_visibly(tmp_path, monkeypatch):
    enable_runtime(monkeypatch)
    from vsph_leads.agent_runtime.contracts import ProviderError

    class FailingProvider:
        model = 'fake-model'

        def complete(self, request):
            raise ProviderError('HTTP 429: rate limited')

    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider', lambda *a, **k: FailingProvider())
    with client(tmp_path) as c:
        token = c.get('/api/session').json()['csrf_token']
        response = c.post(
            '/experiment/agent/api/search', json={'query': 'dental clinics in mumbai', 'provider': 'groq'},
            headers={'Origin': BASE, 'X-CSRF-Token': token},
        )
    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'failed'
    assert 'provider_error' in body['reason'] and '429' in body['reason']
    assert body['leads'] == []


def test_score_leads_precision_recall():
    leads = [
        Lead(name='World Dental Specialities', website='https://www.world-dent.com/', source_url='https://world-dent.com/'),
        Lead(name='Invented Clinic', website='https://invented.test/', source_url='https://invented.test/'),
    ]
    scores = score_leads(leads, FIXTURE['expected'])
    assert scores['reported'] == 2
    assert scores['expected'] == len(FIXTURE['expected'])
    assert scores['matched'] == 1
    assert scores['precision'] == 0.5
    assert scores['recall'] == round(1 / len(FIXTURE['expected']), 3)
