"""Public API, CLI and worker acceptance against actual synthetic persisted data."""
import json
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from vsph_leads.app import create_app
from vsph_leads.cli import main
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.service import AuditService

BASE = 'http://127.0.0.1:8765'
API = '/api/campaigns'


def config(**changes):
    return {
        'name': 'Management demonstration',
        'skill': {'schema_version': 1, 'skill_id': 'opportunity_finder', 'skill_version': 1,
                  'inputs': {'query': 'campaign demo', 'candidate_limit': 5, 'provider': 'ollama'}},
        'opportunity_target': 3,
        'stages': {'browser': True, 'adaptive': True, 'contact': True},
        **changes,
    }


def auth(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def post(client, path, body, expected=200):
    response = client.post(API + path, json=body, headers=auth(client))
    assert response.status_code == expected, response.text
    return response.json()


def count(db, table):
    engine = engine_for(db)
    try:
        with engine.connect() as conn:
            return conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one()
    finally:
        engine.dispose()


def worker_step(db):
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        return run_worker(engine, discovery, AuditService(engine, discovery), once=True)
    finally:
        engine.dispose()


def finish(db, client, run_id):
    for _ in range(50):
        response = client.get(API + '/runs/' + run_id)
        assert response.status_code == 200, response.text
        detail = response.json()
        if detail['terminal']:
            return detail
        worker_step(db)
    pytest.fail('Campaign did not reach terminal state')


@pytest.fixture
def db(tmp_path):
    path = tmp_path / 'public-campaign.sqlite3'
    initialize(path)
    return path


def test_confirmed_saved_launch_api_cli_and_actual_all_stage_workflow(db, capsys):
    with TestClient(create_app(db), base_url=BASE) as client:
        body = config()
        preview = post(client, '/preview', body)
        assert preview['valid'] and preview['effective']['provider'] == 'ollama'
        assert preview['authorized_external_requests'] == preview['authorized_model_calls'] == 0
        draft = post(client, '/drafts', body, 201)
        assert draft['revision'] == 1
        for table in ('campaign_runs', 'campaign_activations', 'source_runs', 'runs', 'jobs'):
            assert count(db, table) == 0
        path = '/drafts/' + draft['id'] + '/launch'
        spec = {'draft_revision': 1, 'request_id': 'public-confirmed', 'confirmed': True}
        post(client, path, {**spec, 'confirmed': False}, 409)
        assert client.post(API + path, json=spec).status_code == 403
        queued = post(client, path, spec, 202)
        assert queued['status'] == 'queued'
        assert post(client, path, spec, 202) == queued
        assert count(db, 'campaign_runs') == count(db, 'campaign_activations') == 1
        assert count(db, 'source_runs') == 0
        # Reopen and edit without modifying the frozen execution snapshot.
        edited = client.put(API + '/drafts/' + draft['id'], headers=auth(client),
            json={'expected_revision': 1, 'request': config(name='Later revision')})
        assert edited.status_code == 200 and edited.json()['revision'] == 2
        post(client, path, {**spec, 'request_id': 'stale-launch'}, 409)
        run_id = queued['id']
        assert main(['--db', str(db), 'campaign', 'launch', draft['id'], '--revision', '1',
                     '--request-id', 'public-confirmed', '--confirm']) == 0
        assert json.loads(capsys.readouterr().out)['id'] == run_id
        # Worker runs on an independent connection; API never executes research.
        worker_step(db)
        partial = client.get(API + '/runs/' + run_id).json()
        assert partial['run']['status'] == 'running'
        assert len(partial['candidates']) == 4
        assert partial['run']['config']['name'] == body['name']
        done = finish(db, client, run_id)
        assert done['run']['status'] == 'partial'
        assert done['run']['stop_reason'] == 'candidate_queue_exhausted'
        assert [c['candidate']['status'] for c in done['candidates']] == [
            'qualified', 'rejected', 'inconclusive', 'inconclusive']
        assert [a['outcome'] for a in done['ranked']] == ['qualified','inconclusive','inconclusive','rejected']
        assert {a['assessment_id'] for a in done['ranked']} == {c['candidate']['assessment_id'] for c in done['candidates']}
        assert all(c['assessment']['assessment_id'] == c['candidate']['assessment_id']
                   for c in done['candidates'])
        assert len([r for r in done['reservations'] if r['stage_id'].endswith(':browser')]) == 2
        assert all(r['attempted'] is not None for r in done['reservations'])
        assert done['remaining']['browser_tasks'] == 8
        assert client.get('/api/overview').status_code == 200
        assert client.get(API + '/runs').json()['total'] == 1
        assert main(['--db', str(db), 'campaign', 'status', run_id]) == 0
        assert json.loads(capsys.readouterr().out) == done
        # Later independent qualification must not replace the historical result.
        first = done['candidates'][0]
        company = first['candidate']['company_id']
        foreign = client.post('/api/companies/' + company + '/opportunities',
                              json={'confirmed': True}, headers=auth(client))
        assert foreign.status_code == 200
        assert client.get(API + '/runs/' + run_id).json()['candidates'][0]['assessment'] == first['assessment']
        artifact = next(e for e in first['assessment']['evidence'] if e['artifact_id'])
        url = f"/api/companies/{company}/browser-audits/{artifact['parent_id']}/artifacts/{artifact['artifact_id']}"
        response = client.get(url)
        assert response.status_code == 200 and response.content.startswith(b'\x89PNG')
        # Reconnect after event page boundary; ordered and no duplicate terminal event.
        page = client.get(API + '/runs/' + run_id + '/event-page?limit=3').json()
        assert [e['sequence'] for e in page['items']] == [1,2,3]
        assert page['terminal'] and page['last_sequence'] == done['last_sequence']
        stream = client.get(API + '/runs/' + run_id + '/events?after=1',
                            headers={'Last-Event-ID': '3'})
        assert stream.status_code == 200
        assert [int(x) for x in re.findall(r'^id: (\d+)$', stream.text, re.M)] == list(range(4, done['last_sequence'] + 1))
        assert stream.text.count('CAMPAIGN_TERMINATED') == 1 and 'event: end' in stream.text
        assert post(client, '/runs/' + run_id + '/cancel', {}) == done['run']


def test_direct_skill_launch_atomic_replay_and_conflict(db, capsys, tmp_path):
    body = config(opportunity_target=1)
    payload = {'request': body, 'request_id': 'direct', 'confirmed': True}
    with TestClient(create_app(db), base_url=BASE) as client:
        post(client, '/launch', {**payload, 'confirmed': False}, 409)
        assert count(db, 'campaign_drafts') == 0
        run = post(client, '/launch', payload, 202)
        path = tmp_path / 'campaign.json'
        path.write_text(json.dumps(body), encoding='utf-8')
        assert main(['--db', str(db), 'campaign', 'launch-skill', str(path),
                     '--request-id', 'direct', '--confirm']) == 0
        assert json.loads(capsys.readouterr().out)['id'] == run['id']
        post(client, '/launch', {**payload, 'request': config(opportunity_target=2)}, 409)
        assert count(db, 'campaign_drafts') == count(db, 'campaign_runs') == 1
        post(client, '/runs/' + run['id'] + '/cancel', {})
        cancelled = finish(db, client, run['id'])
        assert cancelled['run']['status'] == 'cancelled'
        assert cancelled['candidates'] == [] and count(db, 'source_runs') == 0


def test_activation_transaction_rollback_and_retry(db):
    engine = engine_for(db)
    try:
        with TestClient(create_app(db), base_url=BASE) as client:
            draft = post(client, '/drafts', config(), 201)
            with engine.begin() as conn:
                conn.exec_driver_sql("""
                    CREATE TRIGGER reject_activation BEFORE INSERT ON campaign_activations
                    BEGIN SELECT RAISE(ABORT, 'synthetic activation failure'); END
                """)
            path = '/drafts/' + draft['id'] + '/launch'
            spec = {'draft_revision': 1, 'request_id': 'rollback', 'confirmed': True}
            post(client, path, spec, 503)
            assert count(db, 'campaign_runs') == count(db, 'campaign_events') == 0
            with engine.begin() as conn:
                conn.exec_driver_sql('DROP TRIGGER reject_activation')
            post(client, path, spec, 202)
            assert count(db, 'campaign_runs') == count(db, 'campaign_activations') == 1
    finally:
        engine.dispose()


def test_api_denies_live_source_and_foreign_origin(db):
    with TestClient(create_app(db), base_url=BASE) as client:
        body = config()
        body['skill']['inputs']['source_id'] = 'live_directory'
        assert not post(client, '/preview', body)['valid']
        post(client, '/launch', {'request': body, 'request_id': 'live', 'confirmed': True}, 422)
        assert client.post(API + '/drafts', json=config(),
                           headers={**auth(client), 'Origin': 'https://external.invalid'}).status_code == 403
        assert client.get(API + '/runs', headers={'Host': 'external.invalid'}).status_code == 403
        assert client.get(API + '/runs/missing').status_code == 404
        assert client.get(API + '/runs/missing/events').status_code == 404
        assert count(db, 'campaign_runs') == 0


def test_concurrent_public_launch_one_snapshot_and_activation(db):
    with TestClient(create_app(db), base_url=BASE) as client:
        token = auth(client)
        payload = {'request': config(opportunity_target=1), 'request_id': 'parallel', 'confirmed': True}
        def launch_one(_):
            response = client.post(API + '/launch', json=payload, headers=token)
            assert response.status_code == 202, response.text
            return response.json()['id']
        with ThreadPoolExecutor(max_workers=4) as pool:
            assert len(set(pool.map(launch_one, range(4)))) == 1
        assert count(db, 'campaign_runs') == count(db, 'campaign_activations') == 1
        assert count(db, 'campaign_events') == 2


def test_candidate_limit_reports_unconsumed_recorded_cursor(db):
    body = config(opportunity_target=2, stages={'browser': False, 'adaptive': False, 'contact': False})
    body['skill']['inputs'].update(candidate_limit=2, provider='none')
    with TestClient(create_app(db), base_url=BASE) as client:
        run = post(client, '/launch', {'request': body, 'request_id': 'limit', 'confirmed': True}, 202)
        result = finish(db, client, run['id'])
        assert result['run']['stop_reason'] == 'candidate_limit_reached'
        assert len(result['candidates']) == 1  # two observations include the Lumen alias
        assert len(result['ranked']) == 1


def test_cancel_after_child_lease_denies_browser_effect(db, monkeypatch):
    from vsph_leads.browser_audit.service import BrowserAuditService
    from vsph_leads.browser_audit.durable import BrowserJobHandler
    from vsph_leads.durable_run.store import RunStore
    with TestClient(create_app(db), base_url=BASE) as client:
        body = config()
        run = post(client, '/launch', {'request': body, 'request_id': 'guard', 'confirmed': True}, 202)
        coordinator = client.app.state.campaigns.coordinator
        coordinator.advance(run['id'])  # discovery
        coordinator.advance(run['id'])  # queue HTTP
        worker_step(db)  # execute HTTP
        coordinator.advance(run['id'])  # reconcile HTTP
        coordinator.advance(run['id'])  # queue browser
        engine = engine_for(db)
        try:
            store = RunStore(engine)
            lease = store.lease('guard-test', 30)
            assert lease is not None
            post(client, '/runs/' + run['id'] + '/cancel', {})
            def forbidden(*args, **kwargs):
                pytest.fail('Browser effect occurred after parent cancellation')
            monkeypatch.setattr(BrowserAuditService, 'run', forbidden)
            discovery = DiscoveryService(engine)
            browser = BrowserAuditService(engine, discovery, AuditService(engine, discovery), db)
            BrowserJobHandler(browser).execute(store, lease)
            assert store.get_run(lease.run_id).status == 'cancelled'
        finally:
            engine.dispose()
        result = finish(db, client, run['id'])
        assert result['run']['status'] == 'cancelled'
        assert result['ranked'] == []
