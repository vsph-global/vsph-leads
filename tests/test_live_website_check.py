from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from vsph_leads.agent_runtime import site_review
from vsph_leads.agent_runtime.net import PublicResponse
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'
SITE = 'https://example.com/'


def reply(body=b'<html><head><title>Dental</title><meta name="viewport" content="width=device-width"></head><body>Clinic</body></html>', status=200, truncated=False):
    return PublicResponse(status, SITE, {'content-type': 'text/html'}, body, truncated)


def test_homepage_reports_observed_not_assumed(monkeypatch):
    fetch = Mock(return_value=reply())
    monkeypatch.setattr(site_review, 'get_public', fetch)
    result = site_review.check_homepage(SITE+'contact?q=private')
    fetch.assert_called_once_with(SITE, max_bytes=524288, timeout=15)
    assert result['status'] == 'completed'
    checks = {item['label']: item['status'] for item in result['findings']}
    assert checks == {'Website response':'pass', 'HTTPS':'pass', 'Page title':'pass',
                      'Meta description':'finding', 'Mobile viewport hint':'pass'}


@pytest.mark.parametrize('response,expected',[(reply(status=403),'blocked'),(reply(truncated=True),'partial'),(reply(status=404),'unavailable')])
def test_no_missing_metadata_claims_for_incomplete_observations(monkeypatch, response, expected):
    monkeypatch.setattr(site_review, 'get_public', Mock(return_value=response))
    result = site_review.check_homepage(SITE)
    assert result['status'] == expected
    assert not any(i['label']=='Meta description' for i in result['findings'])


def test_only_saved_live_website_is_checked(monkeypatch,tmp_path):
    db = tmp_path/'test.sqlite'
    initialize(db)
    app = create_app(db)
    fetch = Mock(return_value=reply())
    monkeypatch.setattr(site_review, 'get_public', fetch)
    with TestClient(app, base_url=BASE) as c:
        csrf = {'Origin':BASE,'X-CSRF-Token':c.get('/api/session').json()['csrf_token']}
        lead = {'name':'Example Dental','source_url':SITE,'website':SITE,'observed_at':'2026-12-23T00:00:00Z','field_sources':{'name':[SITE],'website':[SITE]}}
        ids = app.state.discovery.import_live('run-check','dentists','gemini','test',[lead])
        route = '/api/companies/'+ids[0]+'/live-website-check'
        assert c.post(route, headers=csrf, json={'url':'http://localhost/'}).status_code == 422
        assert c.post('/api/companies/does-not-exist/live-website-check',headers=csrf,json={}).status_code == 404
        fetch.assert_not_called()
        r = c.post(route,headers=csrf,json={})
        assert r.status_code == 200, r.text
        assert r.json()['status'] == 'completed'
        fetch.assert_called_once()
