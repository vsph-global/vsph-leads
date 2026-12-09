"""Automatic parent transitions through real discovery, child jobs and qualification."""
from pathlib import Path

import pytest
from sqlalchemy import text

from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.campaign_journey.budget import Allowance
from vsph_leads.campaign_journey.configuration import CampaignDraftRequest, StageOptions
from vsph_leads.campaign_journey.coordinator import CampaignCoordinator
from vsph_leads.campaign_journey.discovery_stage import TERMINAL
from vsph_leads.campaign_journey.store import CampaignConflict, CampaignStore, QueueRequest
from vsph_leads.contact_research.service import ContactService
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.service import DurableRunService
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.campaign_fixtures import FIXTURES
from vsph_leads.http_audit.service import AuditService
from vsph_leads.qualification.service import QualificationService
from vsph_leads.skill_draft.registry import DraftRequest


def services(engine):
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    durable = DurableRunService(engine, discovery, audit)
    qualification = QualificationService(engine, discovery, audit,
        BrowserAuditService(engine, discovery, audit, Path(engine.url.database)),
        durable, ContactService(engine, discovery))
    return discovery, audit, durable, qualification


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / 'parent.sqlite3'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery, audit, durable, qualification = services(engine)
        yield engine, discovery, audit, durable, qualification, CampaignCoordinator(
            engine, discovery, durable, qualification)
    finally:
        engine.dispose()


def queued(engine, **kwargs):
    store = CampaignStore(engine)
    draft = store.create_draft(CampaignDraftRequest(
        name='Automatic campaign', skill=DraftRequest(schema_version=1,
        skill_id='opportunity_finder', skill_version=1,
        inputs={'query': 'campaign demo', 'candidate_limit': 5}), **kwargs))
    return store._record_queued_snapshot(draft.id, QueueRequest(
        request_id='confirmed-launch', draft_revision=1, confirmed=True))


def drain(engine, discovery, audit, run_id):
    store = CampaignStore(engine)
    for _ in range(40):
        run = store.get_run(run_id)
        if run.status in TERMINAL:
            return run
        # Rebuild worker-side services between steps, as on a process restart.
        run_worker(engine, discovery, audit, once=True)
    pytest.fail('Campaign did not reach a terminal state within bounded steps.')


def test_automatic_multi_candidate_execution_reuses_worker(workspace):
    engine, discovery, audit, _, qualification, coordinator = workspace
    run = queued(engine)
    coordinator.activate(run.id, confirmed=True)
    result = drain(engine, discovery, audit, run.id)
    assert result.status == 'partial' and result.stop_reason == 'candidate_queue_exhausted'
    candidates = coordinator.source.candidates(run.id)
    assert [c.status for c in candidates] == ['qualified', 'inconclusive', 'inconclusive', 'inconclusive']
    assert all(c.assessment_id for c in candidates)
    assert len({c.assessment_id for c in candidates}) == 4
    assert candidates[2].reason == 'http_unavailable'
    assert candidates[3].reason == 'unresolved_fixture_identity'
    page = qualification.page()
    assert page.total == 4
    qualified = next(item for item in page.items if item.company_id == FIXTURES[0].company_id)
    assert qualified.assessment_id == candidates[0].assessment_id
    assert qualified.contact_availability == 'supported_channel'
    assert all(e.parent_id == qualified.contact_run_id for e in qualified.evidence if e.kind == 'contact')
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM campaign_children')).scalar_one() == 5
    ledger = coordinator.source.reservations(run.id)
    assert len(ledger) == 6 and all(r.attempted is not None for r in ledger)
    events = coordinator.source.events(run.id)
    assert events[-1].event_type == 'CAMPAIGN_TERMINATED'
    assert coordinator.advance(run.id) is False
    assert coordinator.source.events(run.id) == events


def test_target_reached_stops_before_later_candidate_dispatch(workspace):
    engine, discovery, audit, _, _, coordinator = workspace
    run = queued(engine, opportunity_target=1)
    coordinator.activate(run.id, confirmed=True)
    result = drain(engine, discovery, audit, run.id)
    assert result.status == 'completed' and result.stop_reason == 'opportunity_target_reached'
    candidates = coordinator.source.candidates(run.id)
    assert [c.status for c in candidates] == ['qualified', 'skipped', 'skipped', 'skipped']
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM campaign_children')).scalar_one() == 2


def test_unactivated_snapshot_is_not_executed(workspace):
    engine, discovery, audit, _, _, coordinator = workspace
    run = queued(engine)
    assert run_worker(engine, discovery, audit, once=True) == 0
    assert coordinator.store.get_run(run.id) == run
    with pytest.raises(CampaignConflict, match='confirmation'):
        coordinator.activate(run.id)
    with pytest.raises(CampaignConflict, match='not activated'):
        coordinator.advance(run.id)
    assert coordinator.source.candidates(run.id) == []


def test_optional_stage_activation_is_rejected_not_silently_skipped(workspace):
    engine, _, _, _, _, coordinator = workspace
    run = queued(engine, stages=StageOptions(browser=True))
    with pytest.raises(CampaignConflict, match='optional stages'):
        coordinator.activate(run.id, confirmed=True)
    assert coordinator.active_ids() == []


def test_cancellation_only_cancels_owned_child(workspace):
    engine, discovery, audit, durable, _, coordinator = workspace
    from vsph_leads.durable_run.contracts import SaveDraftRequest, StartRunRequest
    unrelated = durable.save_draft(SaveDraftRequest(draft=DraftRequest(
        schema_version=1, skill_id='website_audit', skill_version=1,
        inputs={'company_id': _seed_company(discovery)}), fixture='healthy'))
    other = durable.start(unrelated.id, StartRunRequest(request_id='unrelated', confirmed=True))
    run = queued(engine)
    coordinator.activate(run.id, confirmed=True)
    coordinator.advance(run.id)
    coordinator.advance(run.id)
    candidate = coordinator.source.candidates(run.id)[0]
    with engine.connect() as conn:
        child_id = conn.execute(text('SELECT child_run_id FROM campaign_children')).scalar_one()
    coordinator.cancel(run.id)
    coordinator.advance(run.id)
    assert durable.get_run(child_id).status == 'cancelled'
    assert durable.get_run(other.id).status == 'queued'
    coordinator.advance(run.id)
    coordinator.advance(run.id)
    assert coordinator.store.get_run(run.id).status == 'cancelled'
    assert all(c.status == 'cancelled' for c in coordinator.source.candidates(run.id))
    assert all(r.charged == Allowance() for r in coordinator.source.reservations(run.id)
               if r.candidate_id == candidate.company_id)


def _seed_company(discovery):
    from vsph_leads.discovery.contracts import Seed
    from vsph_leads.db import ROOT
    return discovery.import_seed(Seed.model_validate_json((ROOT / 'tests/contracts/seed.json').read_text())).business.id


def test_budget_exhaustion_does_not_enqueue_over_limit(workspace):
    engine, discovery, audit, _, _, coordinator = workspace
    run = queued(engine, campaign_limit=Allowance(source_requests=1, http_requests=8, tool_calls=1))
    coordinator.activate(run.id, confirmed=True)
    result = drain(engine, discovery, audit, run.id)
    assert result.status == 'partial'
    candidates = coordinator.source.candidates(run.id)
    assert candidates[0].status == 'qualified'
    assert candidates[0].reason == 'contact_budget_exhausted'
    assert [c.status for c in candidates[1:3]] == ['skipped', 'skipped']
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM campaign_children')).scalar_one() == 1


def test_activation_and_terminal_replay_are_idempotent(workspace):
    engine, discovery, audit, _, _, coordinator = workspace
    run = queued(engine, opportunity_target=1)
    coordinator.activate(run.id, confirmed=True)
    coordinator.activate(run.id, confirmed=True)
    assert sum(e.event_type == 'CAMPAIGN_ACTIVATED' for e in coordinator.source.events(run.id)) == 1
    done = drain(engine, discovery, audit, run.id)
    assert coordinator.activate(run.id, confirmed=True) == done
    assert coordinator.cancel(run.id) == done


def test_parent_lease_expiry_recovery_and_stale_writer_rejection(workspace, monkeypatch):
    from datetime import timedelta
    from vsph_leads.campaign_journey import fencing
    engine, discovery, audit, _, _, coordinator = workspace
    run = queued(engine)
    coordinator.activate(run.id, confirmed=True)
    old = fencing.claim(coordinator.store, run.id, seconds=30)
    assert old is not None
    assert coordinator.advance(run.id) is False
    with pytest.raises(fencing.StaleCampaignLease):
        coordinator.source.advance_discovery(run.id)
    coordinator.source.advance_discovery(run.id, lease=old)
    company = coordinator.source.candidates(run.id)[0].company_id
    child = coordinator.children.dispatch(run.id, company, 'http', lease=old)
    clock = fencing._now()
    monkeypatch.setattr(fencing, '_now', lambda: clock + timedelta(seconds=31))
    new = fencing.claim(coordinator.store, run.id)
    assert new is not None and new.token > old.token
    with pytest.raises(fencing.StaleCampaignLease):
        coordinator.children.dispatch(run.id, company, 'http', lease=old)
    fencing.release(coordinator.store, old)
    assert coordinator.children.dispatch(run.id, company, 'http', lease=new) == child
    assert fencing.claim(coordinator.store, run.id) is None
    fencing.release(coordinator.store, new)
    run_worker(engine, discovery, audit, once=True)
    coordinator.advance(run.id)
    assert sum(e.event_type == 'CHILD_QUEUED' for e in coordinator.source.events(run.id)) == 1


def _ready_to_qualify(engine, discovery, audit, coordinator):
    run = queued(engine, stages=StageOptions(contact=False))
    coordinator.activate(run.id, confirmed=True)
    coordinator.advance(run.id)  # discovery
    coordinator.advance(run.id)  # HTTP queued
    assert run_worker(engine, discovery, audit, once=True) == 1
    coordinator.advance(run.id)  # HTTP reconciled
    assert coordinator.source.candidates(run.id)[0].assessment_id is None
    return run


def test_cancellation_before_assessment_publication_rolls_back(workspace, monkeypatch):
    engine, discovery, audit, _, qualification, coordinator = workspace
    run = _ready_to_qualify(engine, discovery, audit, coordinator)
    evaluate = qualification.evaluate

    def race(*args, **kwargs):
        coordinator.cancel(run.id)
        return evaluate(*args, **kwargs)

    monkeypatch.setattr(qualification, 'evaluate', race)
    with pytest.raises(CampaignConflict, match='active assessment scope'):
        coordinator.advance(run.id)
    assert qualification.page().total == 0
    assert coordinator.source.candidates(run.id)[0].assessment_id is None
    coordinator.advance(run.id)
    assert coordinator.store.get_run(run.id).status == 'cancelled'


def test_assessment_link_failure_rolls_back_and_can_retry(workspace):
    from sqlalchemy.exc import IntegrityError
    engine, discovery, audit, _, qualification, coordinator = workspace
    run = _ready_to_qualify(engine, discovery, audit, coordinator)
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TRIGGER reject_candidate_assessment BEFORE UPDATE OF assessment_id ON campaign_candidates
            WHEN NEW.assessment_id IS NOT NULL
            BEGIN SELECT RAISE(ABORT, 'synthetic association failure'); END
        """)
    with pytest.raises(IntegrityError, match='synthetic association failure'):
        coordinator.advance(run.id)
    assert qualification.page().total == 0
    assert coordinator.source.candidates(run.id)[0].assessment_id is None
    with engine.begin() as conn:
        conn.exec_driver_sql('DROP TRIGGER reject_candidate_assessment')
    assert coordinator.advance(run.id)
    assert qualification.page().total == 1
    assert coordinator.source.candidates(run.id)[0].assessment_id is not None


def test_concurrent_parent_claims_have_one_winner(workspace):
    from concurrent.futures import ThreadPoolExecutor
    from vsph_leads.campaign_journey.fencing import claim, release
    engine, _, _, _, _, coordinator = workspace
    run = queued(engine)
    coordinator.activate(run.id, confirmed=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        leases = list(pool.map(lambda _: claim(coordinator.store, run.id), range(4)))
    winners = [lease for lease in leases if lease is not None]
    assert len(winners) == 1
    release(coordinator.store, winners[0])
    assert coordinator.advance(run.id)
