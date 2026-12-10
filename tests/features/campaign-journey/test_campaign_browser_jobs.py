"""Durable browser job execution and crash recovery on real persisted records."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text

from vsph_leads.browser_audit.contracts import BrowserRequest
from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.discovery.source import SourceRequest
from vsph_leads.durable_run.contracts import (
    BrowserCheckpoint, BrowserJobResult, BrowserRunConfig, BudgetLimits, StartRunRequest,
)
from vsph_leads.durable_run.service import DurableRunService, RunConflict
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.campaign_fixtures import FIXTURES
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / 'browser-jobs.sqlite3'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        discovery.discover(SourceRequest(query='campaign demo', confirmed=True))
        audit = AuditService(engine, discovery)
        durable = DurableRunService(engine, discovery, audit)
        browser = BrowserAuditService(engine, discovery, audit, db)
        yield engine, discovery, audit, durable, browser
    finally:
        engine.dispose()


def enqueue(workspace):
    # This internal seam is deliberately not exposed by public run launch.
    _, _, audit, durable, _ = workspace
    fixture = FIXTURES[0]
    http = audit.run(fixture.company_id, AuditRequest(request_id='browser-parent',
        confirmed=True, fixture=fixture.http_fixture))
    config = BrowserRunConfig(company_id=fixture.company_id, business_name=fixture.name,
        website_target=fixture.target, http_audit_id=http.id,
        http_evidence_id=next(o.evidence_id for o in http.observations if o.check_id == 'A-01'),
        fixture='broken', effective={'company_id': fixture.company_id},
        limits=BudgetLimits(http_requests=0, model_decisions=0, tool_calls=1))
    draft_id, run_id, job_id = (str(uuid4()) for _ in range(3))
    now = datetime.now(timezone.utc)
    store = durable.store
    assert store.insert_draft(draft_id, fixture.company_id, config.skill_id, 1, 1,
                              config.model_dump_json(), now)
    assert store.create_run(run_id, draft_id, fixture.company_id,
                            config.model_dump_json(), job_id, now)
    return durable.get_run(run_id)


def expire(workspace, run):
    engine, _, _, durable, _ = workspace
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    with engine.begin() as conn:
        conn.execute(text('UPDATE jobs SET lease_expires_at=:past WHERE id=:id'),
                     dict(past=past, id=run.job.id))
    assert durable.store.reconcile() == 1


def intent_for(workspace, run):
    durable = workspace[3]
    leased = durable.store.lease('crashed-browser-worker', 30)
    assert leased.run_id == run.id
    durable.store.save_checkpoint(leased, BrowserCheckpoint(
        phase='browser_intent', browser_request_id=run.job.id))


def forbidden(*args, **kwargs):
    pytest.fail('Unexpected second browser capture')


def test_durable_browser_worker_executes_actual_capture(workspace):
    engine, discovery, audit, durable, browser = workspace
    run = enqueue(workspace)
    with pytest.raises(RunConflict, match='owning campaign'):
        durable.start(run.draft_id, StartRunRequest(request_id='standalone', confirmed=True))
    assert run_worker(engine, discovery, audit, once=True) == 1
    done = durable.get_run(run.id)
    assert done.status == 'completed'
    assert isinstance(done.job.result, BrowserJobResult)
    assert done.job.result.captures == 2
    assert done.budget.tool_calls == 1 and done.budget.http_requests == 0
    captured = browser._audit(run.company_id, done.job.result.browser_audit_id)
    assert captured.http_audit_id == run.config.http_audit_id
    assert all(browser.get_artifact(run.company_id, captured.id, c.artifact.id)
               for c in captured.captures)
    assert run_worker(engine, discovery, audit, once=True) == 0


def test_interrupted_intent_without_capture_never_replays_browser(workspace, monkeypatch):
    engine, discovery, audit, durable, browser = workspace
    run = enqueue(workspace)
    intent_for(workspace, run)
    expire(workspace, run)
    monkeypatch.setattr(BrowserAuditService, 'run', forbidden)
    assert run_worker(engine, discovery, audit, once=True) == 1
    done = durable.get_run(run.id)
    assert done.status == 'failed'
    assert done.stop_reason == 'browser_interrupted_ambiguous'
    assert done.job.result is None and done.job.attempt == 2
    assert browser.history(run.company_id).total == 0


def test_recovery_reuses_committed_capture_without_second_effect(workspace, monkeypatch):
    engine, discovery, audit, durable, browser = workspace
    run = enqueue(workspace)
    intent_for(workspace, run)
    config = run.config
    captured = browser.run(run.company_id, BrowserRequest(request_id=run.job.id, confirmed=True,
        http_audit_id=config.http_audit_id, http_evidence_id=config.http_evidence_id,
        fixture=config.fixture))
    assert captured.status == 'completed'
    expire(workspace, run)
    monkeypatch.setattr(BrowserAuditService, 'run', forbidden)
    assert run_worker(engine, discovery, audit, once=True) == 1
    done = durable.get_run(run.id)
    assert done.status == 'completed' and done.job.attempt == 2
    assert done.job.result.browser_audit_id == captured.id
    assert browser.history(run.company_id).total == 1


def test_cancelled_queued_browser_job_does_not_capture(workspace, monkeypatch):
    engine, discovery, audit, durable, browser = workspace
    run = enqueue(workspace)
    assert durable.cancel(run.id).status == 'cancelled'
    monkeypatch.setattr(BrowserAuditService, 'run', forbidden)
    assert run_worker(engine, discovery, audit, once=True) == 0
    assert browser.history(run.company_id).total == 0


def test_cancellation_wins_during_browser_result_commit(workspace, monkeypatch):
    engine, discovery, audit, durable, _ = workspace
    run = enqueue(workspace)
    original = durable.store.__class__.finish

    def race(self, leased, *args, **kwargs):
        if leased.run_id == run.id:
            durable.cancel(run.id)
        return original(self, leased, *args, **kwargs)

    monkeypatch.setattr(durable.store.__class__, 'finish', race)
    assert run_worker(engine, discovery, audit, once=True) == 1
    done = durable.get_run(run.id)
    assert done.status == 'cancelled'
    assert done.job.result.browser_status == 'completed'
    assert done.budget.tool_calls == 1
