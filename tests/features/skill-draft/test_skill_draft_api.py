import json
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from vsph_leads.skill_draft.router import router

FIXTURES = json.loads((Path(__file__).parent / 'fixtures/research-draft-v1.json').read_text(encoding='utf-8'))


def test_feature_router_contract_and_policy():
    app = FastAPI()
    lookups = []
    company = SimpleNamespace(id='synthetic-company', business_name='Fictional company',
        website_url='https://sample.example.test/', identity_status='unresolved',
        website_status='candidate_unverified', source_details=None)

    def get(company_id):
        lookups.append(company_id)
        return company if company_id == company.id else None

    app.state.discovery = SimpleNamespace(get=get)
    app.include_router(router)
    with TestClient(app) as client:
        registry = client.get('/api/research-skills').json()
        assert [s['skill_id'] for s in registry] == ['business_discovery', 'website_audit', 'opportunity_finder',
            'contact_research', 'deep_investigation', 'compare_leads']
        assert all(s['version'] == 1 and s['availability'] == 'preview_only' for s in registry)
        for case in FIXTURES:
            response = client.post('/api/research-skills/preview', json=case['request'])
            assert response.status_code == 200, case['name']
            assert response.json() == case['response'], case['name']
        assert not lookups
        request = dict(schema_version=1, skill_id='website_audit', skill_version=1, inputs={'company_id': company.id})
        plan = client.post('/api/research-skills/preview', json=request).json()
        assert plan['valid'] and plan['stored_target']['website_url'] == company.website_url
        assert plan['stored_target']['identity_status'] == 'unresolved' and not plan['execution_eligible']
        assert any('not verified' in reason for reason in plan['blockers'])
        capabilities = {capability['id']: capability for capability in plan['capabilities']}
        assert capabilities['synthetic_http_audit']['available'] is True
        assert capabilities['audit_execution']['available'] is False
        assert lookups == [company.id]
        for payload in [{**request, 'execution_eligible': True}, {**request, 'schema_version': True},
                        {**request, 'inputs': {'company_id': True}}, {**request, 'inputs': {'company_id': 'x'*201}}]:
            assert client.post('/api/research-skills/preview', json=payload).status_code == 422
        assert client.post('/api/research-skills/start', json=request).status_code == 404
        assert lookups == [company.id]
