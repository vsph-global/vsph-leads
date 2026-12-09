"""Campaign child dispatch uses the real durable run worker and persisted budgets."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vsph_leads.campaign_journey.budget import Allowance, BudgetExceeded
from vsph_leads.campaign_journey.child_jobs import CampaignChildJobs
from vsph_leads.campaign_journey.configuration import CampaignDraftRequest
from vsph_leads.campaign_journey.discovery_stage import CampaignDiscovery
from vsph_leads.campaign_journey.store import CampaignConflict, CampaignStore, QueueRequest
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.contracts import ContactJobResult, JobResult
from vsph_leads.durable_run.service import DurableRunService
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.service import AuditService
from vsph_leads.skill_draft.registry import DraftRequest


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / 'children.sqlite3'
    initialize(path)
    engine = engine_for(path)
    try:
        discovery = DiscoveryService(engine)
        audit = AuditService(engine, discovery)
        durable = DurableRunService(engine, discovery, audit)
        store = CampaignStore(engine)
        stage = CampaignDiscovery(engine, discovery)
        yield engine, discovery, audit, durable, store, stage, CampaignChildJobs(engine, discovery, durable)
    finally:
        engine.dispose()


def campaign(store, stage, **kwargs):
    draft = store.create_draft(CampaignDraftRequest(
        name='Child dispatch fixture', skill=DraftRequest(schema_version=1,
        skill_id='opportunity_finder', skill_version=1,
        inputs={'query': 'campaign demo', 'candidate_limit': 5}), **kwargs))
    run = store._record_queued_snapshot(draft.id, QueueRequest(
        request_id='start', draft_revision=1, confirmed=True))
    stage.advance_discovery(run.id)
    return run.id, stage.candidates(run.id)[0].company_id


def test_http_and_contact_children_execute_in_existing_worker(workspace):
    engine, discovery, audit, durable, store, stage, children = workspace
    parent, company = campaign(store, stage)
    http = children.dispatch(parent, company, 'http')
    assert http.status == 'queued'
    assert children.dispatch(parent, company, 'http') == http
    assert len(stage.reservations(parent)) == 2
    assert children.reconcile(parent, company, 'http') == http
    with pytest.raises(CampaignConflict):
        children.dispatch(parent, company, 'contact')
    assert run_worker(engine, discovery, audit, once=True) == 1
    finished = children.reconcile(parent, company, 'http')
    assert finished.status == 'completed' and isinstance(finished.job.result, JobResult)
    events = stage.events(parent)
    assert children.reconcile(parent, company, 'http') == finished
    assert stage.events(parent) == events
    contact = children.dispatch(parent, company, 'contact')
    assert contact.id != http.id and contact.job.id != http.job.id
    assert run_worker(engine, discovery, audit, once=True) == 1
    result = children.reconcile(parent, company, 'contact')
    assert result.status == 'completed' and isinstance(result.job.result, ContactJobResult)
    records = {r.stage_id: r for r in stage.reservations(parent)}
    assert records[f'{company}:http'].confirmed.http_requests == finished.job.result.requests_used
    assert records[f'{company}:contact'].confirmed.contact_requests == result.job.result.requests_used
    assert records[f'{company}:contact'].confirmed.http_requests == result.job.result.requests_used
    assert stage.candidates(parent)[0].status == 'running'
    assert store.get_run(parent).status == 'running'  # qualification not integrated


def test_child_dispatch_rolls_back_reservation_and_job_together(workspace):
    engine, _, _, _, store, stage, children = workspace
    parent, company = campaign(store, stage)
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TRIGGER fail_campaign_link BEFORE INSERT ON campaign_children
            BEGIN SELECT RAISE(ABORT, 'synthetic child link failure'); END
        """)
    with pytest.raises(IntegrityError, match='synthetic child link failure'):
        children.dispatch(parent, company, 'http')
    assert len(stage.reservations(parent)) == 1
    assert stage.candidates(parent)[0].status == 'pending'
    with engine.begin() as conn:
        for table in ('runs', 'jobs', 'campaign_children'):
            assert conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() == 0
        conn.exec_driver_sql('DROP TRIGGER fail_campaign_link')
    assert children.dispatch(parent, company, 'http').status == 'queued'


def test_concurrent_dispatch_reuses_owned_child(workspace):
    engine, discovery, _, durable, store, stage, children = workspace
    parent, company = campaign(store, stage)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: children.dispatch(parent, company, 'http'), range(4)))
    assert len({r.id for r in results}) == 1
    restarted = CampaignChildJobs(engine, discovery, durable)
    assert restarted.dispatch(parent, company, 'http') == results[0]
    assert len(stage.reservations(parent)) == 2
    assert sum(e.event_type == 'CHILD_QUEUED' for e in stage.events(parent)) == 1


def test_aggregate_cap_denies_child_before_enqueue(workspace):
    engine, _, _, _, store, stage, children = workspace
    parent, company = campaign(store, stage, campaign_limit=Allowance(
        source_requests=1, http_requests=8, tool_calls=1))
    children.dispatch(parent, company, 'http')
    # An unreconciled job keeps its entire reservation and prevents another.
    with pytest.raises(CampaignConflict):
        children.dispatch(parent, company, 'contact')
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM jobs')).scalar_one() == 1


def test_contact_reservation_cannot_exceed_remaining_budget(workspace):
    engine, discovery, audit, _, store, stage, children = workspace
    parent, company = campaign(store, stage, campaign_limit=Allowance(
        source_requests=1, http_requests=8, tool_calls=2, contact_requests=8))
    children.dispatch(parent, company, 'http')
    run_worker(engine, discovery, audit, once=True)
    children.reconcile(parent, company, 'http')
    with pytest.raises(BudgetExceeded):
        children.dispatch(parent, company, 'contact')
    assert len(stage.reservations(parent)) == 2
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM jobs')).scalar_one() == 1


def test_cancelled_unstarted_child_releases_reserved_capacity(workspace):
    _, _, _, durable, store, stage, children = workspace
    parent, company = campaign(store, stage)
    child = children.dispatch(parent, company, 'http')
    durable.cancel(child.id)
    result = children.reconcile(parent, company, 'http')
    assert result.status == 'cancelled'
    record = next(r for r in stage.reservations(parent) if r.candidate_id == company)
    assert record.charged == Allowance()


def test_later_candidate_cannot_skip_queue(workspace):
    _, _, _, _, store, stage, children = workspace
    parent, _ = campaign(store, stage)
    second = stage.candidates(parent)[1]
    with pytest.raises(CampaignConflict, match='next pending candidate'):
        children.dispatch(parent, second.company_id, 'http')
    assert len(stage.reservations(parent)) == 1


def test_dispatch_snapshot_survives_competing_commit_between_reads(workspace, monkeypatch):
    """Force the exact interleaving instead of depending on thread scheduling."""
    engine, discovery, _, durable, store, stage, children = workspace
    parent, company = campaign(store, stage)
    delayed = CampaignChildJobs(engine, discovery, durable)
    read_missing = Event()
    winner_committed = Event()
    original_link = delayed._link

    def pause_after_first_lookup(conn, run_id, company_id, job_stage):
        link = original_link(conn, run_id, company_id, job_stage)
        if not read_missing.is_set():
            assert link is None
            read_missing.set()
            assert winner_committed.wait(timeout=15), 'Competing dispatcher did not commit'
        return link

    monkeypatch.setattr(delayed, '_link', pause_after_first_lookup)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(delayed.dispatch, parent, company, 'http')
        try:
            assert read_missing.wait(timeout=15), 'First dispatcher did not reach lookup'
            winner = children.dispatch(parent, company, 'http')
        finally:
            winner_committed.set()
        assert pending.result(timeout=15) == winner

    assert len(stage.reservations(parent)) == 2
    assert sum(e.event_type == 'CHILD_QUEUED' for e in stage.events(parent)) == 1
    with engine.connect() as conn:
        for table in ('runs', 'jobs', 'campaign_children'):
            assert conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() == 1
