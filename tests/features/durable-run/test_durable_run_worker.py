"""TCT-011 durability: independent execution, leases/fencing, recovery, mapping."""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.contracts import BudgetUsage, Checkpoint
from vsph_leads.durable_run.jobs import AuditJobHandler, JobContext
from vsph_leads.durable_run.store import RunStore, StaleLease
from vsph_leads.durable_run.worker import _execute, run_worker
from vsph_leads.http_audit.service import AuditService

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'
DRAFT = {'schema_version': 1, 'skill_id': 'website_audit', 'skill_version': 1,
         'inputs': {'company_id': ASTER_ID}}


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def audit_count(db):
    with sqlite3.connect(db) as connection:
        return connection.execute('SELECT COUNT(*) FROM http_audits').fetchone()[0]


@pytest.fixture
def ready(tmp_path):
    db = tmp_path / 'durable-worker.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post('/api/companies/import', json=ASTER,
                           headers=headers(client)).status_code == 200
        draft = client.post('/api/durable/drafts', json={
            'draft': DRAFT, 'fixture': 'healthy', 'request_limit': 8},
            headers=headers(client)).json()
        run = client.post(f"/api/durable/drafts/{draft['id']}/runs",
                          json={'request_id': 'worker-run', 'confirmed': True},
                          headers=headers(client)).json()
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    yield db, engine, discovery, audit, run
    engine.dispose()


def test_worker_executes_once_and_persists_ordered_terminal_events(ready):
    db, engine, discovery, audit, run = ready
    assert audit_count(db) == 0
    assert run_worker(engine, discovery, audit, once=True) == 1

    store = RunStore(engine)
    current = store.get_run(run['id'])
    assert current is not None
    assert current.status == 'completed' and current.stop_reason == 'audit_completed'
    assert current.job.state == 'succeeded' and current.job.attempt == 1
    assert current.job.result is not None and current.job.result.audit_status == 'completed'
    assert current.budget.model_decisions == 0 and current.budget.tool_calls == 1
    assert current.budget.http_requests == current.job.result.requests_used > 0
    assert audit_count(db) == 1

    batch = store.events_since(run['id'], 0)
    assert [event.event_type for event in batch.items] == [
        'RUN_QUEUED', 'RUN_STARTED', 'JOB_LEASED', 'CHECKPOINT_SAVED', 'TOOL_STARTED',
        'CHECKPOINT_SAVED', 'TOOL_COMPLETED', 'JOB_TERMINATED', 'RUN_TERMINATED']
    assert [event.sequence for event in batch.items] == list(range(1, 10))
    assert batch.terminal and batch.status == 'completed'
    assert run_worker(engine, discovery, audit, once=True) == 0
    assert audit_count(db) == 1


def test_expired_lease_recovers_with_fencing_and_no_duplicate_audit(ready):
    db, engine, discovery, audit, run = ready
    store = RunStore(engine)
    leased = store.lease('worker-a', 30)
    assert leased is not None
    checkpoint = Checkpoint(phase='intent', audit_request_id=leased.job_id)
    store.save_checkpoint(leased, checkpoint)
    # Crash after the local audit write but before the result is committed.
    result = AuditJobHandler(audit).execute(
        JobContext(job_id=leased.job_id, run_id=leased.run_id, company_id=leased.company_id,
                   website_target='https://aster.example.test/', fixture='healthy',
                   request_limit=8), store.get_run(run['id']).config.limits, checkpoint)
    assert result.audit_status == 'completed' and audit_count(db) == 1

    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE jobs SET lease_expires_at='2000-01-01T00:00:00+00:00'")
    assert store.reconcile() == 1
    assert store.get_run(run['id']).status == 'recoverable'
    with pytest.raises(StaleLease):
        store.finish(leased, 'succeeded', 'completed', 'stale', None, BudgetUsage(), [])

    assert run_worker(engine, discovery, audit, max_jobs=1) == 1
    current = store.get_run(run['id'])
    assert current.status == 'completed' and current.job.attempt == 2
    assert audit_count(db) == 1
    events = store.events_since(run['id'], 0).items
    types = [event.event_type for event in events]
    assert 'RUN_RECOVERABLE' in types and 'RECOVERY_STARTED' in types
    assert [event.event_type for event in events if event.event_type == 'JOB_LEASED'] == [
        'JOB_LEASED', 'JOB_LEASED']
    assert [event.attempt for event in events if event.event_type == 'JOB_LEASED'] == [1, 2]
    assert store.events_since(run['id'], current.last_sequence - 1).items[-1].event_type == 'RUN_TERMINATED'


@pytest.mark.parametrize('fixture,status,stop_reason,job_state,tool_event', [
    ('broken', 'partial', 'audit_partial', 'succeeded', 'TOOL_COMPLETED'),
    ('blocked', 'failed', 'audit_blocked', 'failed', 'TOOL_FAILED'),
])
def test_audit_outcome_mapping_is_honest(tmp_path, fixture, status, stop_reason, job_state,
                                        tool_event):
    db = tmp_path / f'mapping-{fixture}.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post('/api/companies/import', json=ASTER, headers=headers(client))
        draft = client.post('/api/durable/drafts', json={
            'draft': DRAFT, 'fixture': fixture, 'request_limit': 8},
            headers=headers(client)).json()
        run = client.post(f"/api/durable/drafts/{draft['id']}/runs",
                          json={'request_id': f'map-{fixture}', 'confirmed': True},
                          headers=headers(client)).json()
    engine = engine_for(db)
    try:
        discovery, audit = DiscoveryService(engine), AuditService(engine, DiscoveryService(engine))
        assert run_worker(engine, discovery, audit, once=True) == 1
        current = RunStore(engine).get_run(run['id'])
        assert current.status == status and current.stop_reason == stop_reason
        assert current.job.state == job_state
        assert current.job.result is not None
        types = [event.event_type for event in RunStore(engine).events_since(run['id'], 0).items]
        assert tool_event in types
    finally:
        engine.dispose()


def test_cancel_is_cooperative_before_execution(ready):
    db, engine, discovery, audit, run = ready
    store = RunStore(engine)
    leased = store.lease('worker-a', 30)
    assert leased is not None
    cancelled = store.request_cancel(run['id'])
    assert cancelled.status == 'cancelling'
    _execute(store, AuditJobHandler(audit), leased)
    current = store.get_run(run['id'])
    assert current.status == 'cancelled' and current.stop_reason == 'cancelled_by_user'
    assert current.job.state == 'cancelled'
    assert audit_count(db) == 0
    types = [event.event_type for event in store.events_since(run['id'], 0).items]
    assert types[-2:] == ['JOB_TERMINATED', 'RUN_TERMINATED']
    assert 'TOOL_STARTED' not in types


def test_budget_bounds_are_applied_to_the_handler(ready):
    db, engine, discovery, audit, run = ready
    assert run_worker(engine, discovery, audit, once=True) == 1
    current = RunStore(engine).get_run(run['id'])
    assert current.job.result is not None
    assert current.budget.http_requests == current.job.result.requests_used <= 8
