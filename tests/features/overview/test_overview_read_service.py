"""Feature-local tests against the accepted workspace and its public fixture APIs."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from itertools import count
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from vsph_leads.app import create_app
from vsph_leads.db import initialize
from vsph_leads.http_audit import service as http_audit_service
from vsph_leads.overview.contracts import OverviewRead

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / 'overview.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        yield db, client, client.app.state.overview


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def dump(db):
    with closing(sqlite3.connect(db)) as connection:
        return tuple(connection.iterdump())


def test_empty_workspace_has_real_zero_counts(workspace):
    db, client, overview = workspace
    before = dump(db)
    snapshot = overview.read()
    assert OverviewRead.model_validate(client.get('/api/overview').json()).metrics == snapshot.metrics
    assert snapshot.scope == 'all_stored_workspace'
    assert snapshot.qualification.total == snapshot.qualification.pending_review == 0
    assert snapshot.analytics is not None
    assert len(snapshot.analytics.daily_activity) == 30
    assert all(day.businesses_observed == day.audit_attempts == 0 for day in snapshot.analytics.daily_activity)
    assert snapshot.analytics.daily_activity[-1].day == snapshot.as_of.date()
    assert snapshot.analytics.review.pending == snapshot.analytics.review.approved == 0
    assert snapshot.metrics.businesses == 0
    assert snapshot.metrics.companies_with_audit_evidence == 0
    assert snapshot.metrics.companies_without_audit_evidence == 0
    assert snapshot.metrics.runs.active == snapshot.metrics.runs.terminal == 0
    assert snapshot.recent_companies == snapshot.active_runs == snapshot.recent_terminal_runs == []
    assert dump(db) == before


def test_distinct_companies_attempts_evidence_and_run_states(workspace, monkeypatch):
    db, client, overview = workspace
    h = headers(client)
    assert client.post('/api/companies/import', json=ASTER, headers=h).status_code == 200
    missing = client.post('/api/companies/import', json={'business_name': 'Missing (fictional)'}, headers=h).json()['business']
    # Exercise strictly ordered completion times independently of host clock resolution.
    # The production history uses audit ID as the tie-breaker for equal timestamps.
    start = datetime.now(timezone.utc).replace(microsecond=0)
    ticks = count()

    class AuditClock(datetime):
        @classmethod
        def now(cls, tz=None):
            instant = start + timedelta(microseconds=next(ticks))
            return instant.astimezone(tz) if tz is not None else instant.replace(tzinfo=None)

    with monkeypatch.context() as clock:
        clock.setattr(http_audit_service, 'datetime', AuditClock)
        audits = []
        for request_id, fixture in (('overview-healthy', 'healthy'), ('overview-blocked', 'blocked')):
            response = client.post(f'/api/companies/{ASTER_ID}/audits', headers=h,
                json={'confirmed': True, 'request_id': request_id, 'fixture': fixture})
            assert response.status_code == 200, response.text
            audits.append(response.json())
    assert datetime.fromisoformat(audits[0]['completed_at']) < datetime.fromisoformat(audits[1]['completed_at'])
    draft = client.post('/api/durable/drafts', headers=h, json={
        'draft': {'schema_version': 1, 'skill_id': 'website_audit', 'skill_version': 1,
                  'inputs': {'company_id': ASTER_ID}}, 'fixture': 'healthy', 'request_limit': 8})
    assert draft.status_code == 201, draft.text
    path = f"/api/durable/drafts/{draft.json()['id']}/runs"
    queued = client.post(path, headers=h, json={'confirmed': True, 'request_id': 'overview-queued'}).json()
    cancelled = client.post(path, headers=h, json={'confirmed': True, 'request_id': 'overview-cancelled'}).json()
    assert client.post(f"/api/durable/runs/{cancelled['id']}/cancel", headers=h, json={}).status_code == 200
    before = dump(db)
    snapshot = overview.read()
    m = snapshot.metrics
    assert m.businesses == 2
    assert m.companies_with_audit_attempts == 1
    assert m.companies_with_audit_evidence == 1
    assert m.companies_without_audit_evidence == 1
    assert m.http.attempts == 2 and m.http.completed == m.http.blocked == 1
    assert snapshot.analytics is not None
    assert sum(day.audit_attempts for day in snapshot.analytics.daily_activity) == 2
    assert sum(day.businesses_observed for day in snapshot.analytics.daily_activity) == 2
    assert m.browser.attempts == 0
    assert m.runs.active == 1 and m.runs.queued == 1
    assert m.runs.terminal == 1 and m.runs.cancelled == 1 and m.runs.completed == 0
    assert [r.id for r in snapshot.active_runs] == [queued['id']]
    assert snapshot.active_runs[0].last_event == 'RUN_QUEUED'
    assert snapshot.active_runs[0].handler == 'synthetic_http_audit_v1'
    assert [r.id for r in snapshot.recent_terminal_runs] == [cancelled['id']]
    companies = {c.id: c for c in snapshot.recent_companies}
    assert companies[ASTER_ID].latest_http.status == 'blocked'
    assert companies[missing['id']].latest_http is None
    assert companies[missing['id']].latest_browser is None
    assert companies[missing['id']].next_action == 'review_missing_website'
    assert dump(db) == before


def test_recorded_observations_do_not_inflate_businesses(workspace):
    db, client, overview = workspace
    for query in ('forge', 'forge refresh'):
        response = client.post('/api/companies/discover', headers=headers(client), json={
            'source_id': 'synthetic_directory_v1', 'query': query, 'confirmed': True})
        assert response.status_code == 200, response.text
    with closing(sqlite3.connect(db)) as connection:
        distinct = connection.execute('SELECT COUNT(*) FROM companies').fetchone()[0]
        observations = connection.execute('SELECT COUNT(*) FROM source_observations').fetchone()[0]
    assert observations > distinct > 0
    before = dump(db)
    first = overview.read()
    second = overview.read()
    assert first.metrics.businesses == distinct
    assert first.analytics is not None
    with closing(sqlite3.connect(db)) as connection:
        expected = dict(connection.execute('SELECT date(o.observed_at), COUNT(DISTINCT r.company_id) '
            'FROM source_observations o JOIN source_records r ON r.id=o.record_id GROUP BY 1'))
    for day in first.analytics.daily_activity:
        assert day.businesses_observed == expected.get(day.day.isoformat(), 0)
    assert first.metrics.companies_with_audit_evidence == 0
    assert [c.id for c in first.recent_companies] == [c.id for c in second.recent_companies]
    assert any(c.next_action == 'resolve_website' for c in first.recent_companies)
    assert dump(db) == before


def test_public_overview_read_only_and_qualification(workspace):
    db, client, _ = workspace
    assert client.get('/api/overview', headers={'Host':'evil.test'}).status_code == 403
    assert client.get('/api/overview', headers={'Origin':'https://evil.test'}).status_code == 403
    assert client.post('/api/overview', json={}).status_code == 403
    h = headers(client)
    assert client.post('/api/companies/import', json=ASTER, headers=h).status_code == 200
    audit = client.post(f'/api/companies/{ASTER_ID}/audits', headers=h,
        json={'confirmed':True,'request_id':'overview-qualification','fixture':'broken'})
    assert audit.status_code == 200, audit.text
    opportunity = client.post(f'/api/companies/{ASTER_ID}/opportunities', headers=h,
        json={'confirmed':True,'http_audit_id':audit.json()['id']})
    assert opportunity.status_code == 200, opportunity.text
    before = dump(db)
    response = client.get('/api/overview')
    assert response.status_code == 200, response.text
    assert response.headers['cache-control'] == 'no-store'
    snapshot = OverviewRead.model_validate(response.json())
    assert snapshot.qualification.total == snapshot.qualification.pending_review == 1
    assert snapshot.qualification.ranked[0].id == opportunity.json()['id']
    assert snapshot.qualification.ranked[0].company_id == ASTER_ID
    assert snapshot.qualification.ranked[0].has_captured_audit_evidence is True
    assert snapshot.qualification.ranked[0].review_disposition is None
    assert dump(db) == before
    oid = opportunity.json()['id']
    endpoint = f'/api/companies/{ASTER_ID}/opportunities/{oid}/review'
    for disposition, pending in (('saved', 1), ('approved', 0), ('deferred', 0), ('unsaved', 1)):
        response = client.post(endpoint, headers=h, json={'disposition':disposition,
            'reason':'Synthetic review regression', 'operator':'overview-test'})
        assert response.status_code == 201, response.text
        before = dump(db)
        snapshot = OverviewRead.model_validate(client.get('/api/overview').json())
        current = snapshot.qualification
        assert snapshot.analytics is not None
        assert snapshot.analytics.review.pending == pending
        assert snapshot.analytics.review.approved == int(disposition == 'approved')
        assert snapshot.analytics.review.deferred == int(disposition == 'deferred')
        assert current.total == 1 and current.pending_review == pending
        assert current.ranked[0].review_disposition == disposition
        assert current.ranked[0].outcome == opportunity.json()['outcome']
        assert dump(db) == before


def test_public_overview_unavailable(workspace, monkeypatch):
    _, client, overview = workspace
    def unavailable():
        raise ValueError('bad stored record')
    monkeypatch.setattr(overview, 'read', unavailable)
    response = client.get('/api/overview')
    assert response.status_code == 503
    assert 'metrics' not in response.json()
