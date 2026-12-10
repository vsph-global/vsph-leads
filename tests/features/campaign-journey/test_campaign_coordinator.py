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


def queued(engine, *, provider='none', **kwargs):
    store = CampaignStore(engine)
    draft = store.create_draft(CampaignDraftRequest(
        name='Automatic campaign', skill=DraftRequest(schema_version=1,
        skill_id='opportunity_finder', skill_version=1,
        inputs={'query': 'campaign demo', 'candidate_limit': 5, 'provider': provider}), **kwargs))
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


def test_browser_stage_activation_is_explicit_and_inert_until_worker(workspace):
    engine, _, _, _, _, coordinator = workspace
    run = queued(engine, stages=StageOptions(browser=True))
    with pytest.raises(CampaignConflict, match='confirmation'):
        coordinator.activate(run.id)
    assert coordinator.active_ids() == []
    coordinator.activate(run.id, confirmed=True)
    assert coordinator.active_ids() == [run.id]
    assert coordinator.source.candidates(run.id) == []
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM jobs')).scalar_one() == 0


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


@pytest.mark.parametrize('provider', ['openai', 'ollama'])
def test_adaptive_campaign_uses_owned_mock_child_and_budget(workspace, provider):
    from vsph_leads.durable_run.contracts import AdaptiveRunConfig, AdaptiveJobResult
    engine, discovery, audit, durable, qualification, coordinator = workspace
    run = queued(engine, provider=provider, opportunity_target=1,
                 stages=StageOptions(adaptive=True))
    coordinator.activate(run.id, confirmed=True)
    done = drain(engine, discovery, audit, run.id)
    assert done.status == 'completed' and done.stop_reason == 'opportunity_target_reached'
    candidate = coordinator.source.candidates(run.id)[0]
    assert candidate.status == 'qualified'
    with engine.connect() as conn:
        links = {row.stage: row.child_run_id for row in conn.execute(text("""
            SELECT stage, child_run_id FROM campaign_children WHERE campaign_run_id=:id
        """), {'id': run.id})}
    assert set(links) == {'http','adaptive','contact'}
    http = durable.get_run(links['http'])
    adaptive = durable.get_run(links['adaptive'])
    assert isinstance(adaptive.config, AdaptiveRunConfig)
    assert adaptive.config.audit_id == http.job.result.audit_id
    assert adaptive.config.provider == provider and adaptive.config.evidence == 'mocked'
    assert isinstance(adaptive.job.result, AdaptiveJobResult)
    result = adaptive.job.result
    assert result.evidence == 'mocked' and result.findings
    assert result.model_usage.attempted > 0 and result.tool_usage.attempted > 0
    record = next(r for r in coordinator.source.reservations(run.id) if r.stage_id.endswith(':adaptive'))
    assert record.allocation == Allowance(model_decisions=4, tool_calls=2)
    assert record.attempted == Allowance(model_decisions=result.model_usage.attempted,
                                         tool_calls=result.tool_usage.attempted)
    assert record.confirmed == Allowance(model_decisions=result.model_usage.confirmed,
                                         tool_calls=result.tool_usage.confirmed)
    assert record.ambiguous == Allowance(model_decisions=result.model_usage.ambiguous,
                                         tool_calls=result.tool_usage.ambiguous)
    item = qualification.page().items[0]
    assert item.assessment_id == candidate.assessment_id
    assert item.adaptive_run_id == adaptive.id
    assert set(item.adaptive_findings) <= {e.id for e in item.evidence if e.kind == 'http'}
    assert item.contact_run_id is not None
    stages = [e.payload['stage'] for e in coordinator.source.events(run.id)
              if e.event_type == 'CHILD_QUEUED']
    assert stages == ['http','adaptive','contact']


def test_adaptive_budget_denial_never_dispatches_model_child(workspace):
    engine, discovery, audit, _, qualification, coordinator = workspace
    run = queued(engine, provider='ollama', stages=StageOptions(adaptive=True),
                 campaign_limit=Allowance(source_requests=1, http_requests=160,
                                          tool_calls=120, contact_requests=80))
    coordinator.activate(run.id, confirmed=True)
    done = drain(engine, discovery, audit, run.id)
    assert done.status == 'partial'
    first = coordinator.source.candidates(run.id)[0]
    assert first.status == 'qualified' and first.reason == 'adaptive_budget_exhausted'
    assert all(r.allocation.model_decisions == 0 for r in coordinator.source.reservations(run.id))
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM campaign_children WHERE stage='adaptive'")).scalar_one() == 0
    assert all(item.adaptive_run_id is None for item in qualification.page().items)


def test_full_campaign_browser_adaptive_contact_and_scoped_qualification(workspace):
    from vsph_leads.durable_run.contracts import BrowserJobResult, BrowserRunConfig
    engine, discovery, audit, durable, qualification, coordinator = workspace
    run = queued(engine, provider='ollama', stages=StageOptions(browser=True, adaptive=True))
    coordinator.activate(run.id, confirmed=True)
    done = drain(engine, discovery, audit, run.id)
    assert done.status == 'partial' and done.stop_reason == 'candidate_queue_exhausted'
    candidates = coordinator.source.candidates(run.id)
    assert [c.status for c in candidates] == ['qualified','rejected','inconclusive','inconclusive']
    assert all(c.assessment_id for c in candidates)
    for candidate in candidates[:2]:
        with engine.connect() as conn:
            links = {row.stage: row.child_run_id for row in conn.execute(text("""
                SELECT stage, child_run_id FROM campaign_children
                WHERE campaign_run_id=:id AND company_id=:company
            """), dict(id=run.id, company=candidate.company_id))}
        assert set(links) == {'http','browser','adaptive','contact'}
        http = durable.get_run(links['http'])
        browser = durable.get_run(links['browser'])
        assert isinstance(browser.config, BrowserRunConfig)
        assert isinstance(browser.job.result, BrowserJobResult)
        assert browser.config.http_audit_id == http.job.result.audit_id
        assert browser.job.result.captures == 2
        item = next(i for i in qualification.page().items if i.company_id == candidate.company_id)
        assert item.assessment_id == candidate.assessment_id
        assert item.adaptive_run_id == links['adaptive'] and item.contact_run_id is not None
        refs = [e for e in item.evidence if e.kind == 'browser']
        assert refs and all(e.parent_id == browser.job.result.browser_audit_id for e in refs)
        assert {e.viewport for e in refs} == {'desktop','mobile'}
        stages = [e.payload['stage'] for e in coordinator.source.events(run.id)
                  if e.event_type == 'CHILD_QUEUED' and e.payload['company_id'] == candidate.company_id]
        assert stages == ['http','browser','adaptive','contact']
    ledger = coordinator.source.reservations(run.id)
    browser_records = [r for r in ledger if r.stage_id.endswith(':browser')]
    assert len(browser_records) == 2
    assert all(r.allocation == r.attempted == r.confirmed == Allowance(browser_tasks=1, tool_calls=1)
               and r.ambiguous == Allowance() for r in browser_records)
    assert all(r.attempted is not None for r in ledger)


def test_browser_budget_exhaustion_stops_before_second_browser(workspace):
    engine, discovery, audit, _, qualification, coordinator = workspace
    run = queued(engine, stages=StageOptions(browser=True),
        campaign_limit=Allowance(source_requests=1, http_requests=160, browser_tasks=1,
                                 tool_calls=120, contact_requests=80))
    coordinator.activate(run.id, confirmed=True)
    done = drain(engine, discovery, audit, run.id)
    assert done.status == 'partial'
    candidates = coordinator.source.candidates(run.id)
    assert candidates[0].status == 'qualified'
    assert candidates[1].status == 'inconclusive' and candidates[1].reason == 'browser_budget_exhausted'
    records = [r for r in coordinator.source.reservations(run.id) if r.stage_id.endswith(':browser')]
    assert len(records) == 1 and records[0].confirmed.browser_tasks == 1
    cedar = next(i for i in qualification.page().items if i.company_id == candidates[1].company_id)
    assert not any(e.kind == 'browser' for e in cedar.evidence)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM campaign_children WHERE stage='browser'")).scalar_one() == 1


def _queued_browser(workspace):
    engine, discovery, audit, durable, _, coordinator = workspace
    run = queued(engine, stages=StageOptions(browser=True))
    coordinator.activate(run.id, confirmed=True)
    coordinator.advance(run.id)  # discovery
    coordinator.advance(run.id)  # queue HTTP
    assert run_worker(engine, discovery, audit, once=True) == 1
    coordinator.advance(run.id)  # reconcile HTTP
    coordinator.advance(run.id)  # queue browser
    with engine.connect() as conn:
        child = conn.execute(text("SELECT child_run_id FROM campaign_children WHERE stage='browser'")).scalar_one()
    return run, durable.get_run(child)


def test_browser_campaign_cancellation_releases_unstarted_reservation(workspace):
    _, _, _, durable, _, coordinator = workspace
    run, browser = _queued_browser(workspace)
    assert browser.status == 'queued'
    coordinator.cancel(run.id)
    coordinator.advance(run.id)
    assert durable.get_run(browser.id).status == 'cancelled'
    coordinator.advance(run.id)
    coordinator.advance(run.id)
    assert coordinator.store.get_run(run.id).status == 'cancelled'
    record = next(r for r in coordinator.source.reservations(run.id) if r.stage_id.endswith(':browser'))
    assert record.allocation == Allowance(browser_tasks=1, tool_calls=1)
    assert record.charged == Allowance()


def test_browser_campaign_interrupted_intent_retains_ambiguous_budget(workspace, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from vsph_leads.durable_run.contracts import BrowserCheckpoint
    engine, discovery, audit, durable, _, coordinator = workspace
    run, browser = _queued_browser(workspace)
    leased = durable.store.lease('interrupted', 30)
    assert leased.run_id == browser.id
    durable.store.save_checkpoint(leased, BrowserCheckpoint(
        phase='browser_intent', browser_request_id=browser.job.id))
    with engine.begin() as conn:
        conn.execute(text('UPDATE jobs SET lease_expires_at=:past WHERE id=:id'),
                     dict(past=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(), id=browser.job.id))
    def forbidden(*args, **kwargs):
        pytest.fail('Interrupted browser intent must not be replayed')
    monkeypatch.setattr(BrowserAuditService, 'run', forbidden)
    assert run_worker(engine, discovery, audit, once=True) == 1
    coordinator.advance(run.id)
    record = next(r for r in coordinator.source.reservations(run.id) if r.stage_id.endswith(':browser'))
    assert record.charged == record.ambiguous == Allowance(browser_tasks=1, tool_calls=1)
    assert record.confirmed == Allowance()
    coordinator.advance(run.id)
    first = coordinator.source.candidates(run.id)[0]
    assert first.status == 'qualified' and first.reason == 'browser_unavailable'


def test_upgrade_browser_ownership_preserves_existing_child_and_reservation(tmp_path):
    import sqlite3
    from contextlib import closing
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.exc import IntegrityError
    from vsph_leads.db import ROOT, require_initialized
    db = tmp_path / 'before-browser.sqlite3'
    backup = tmp_path / 'before-browser-backup.sqlite3'
    engine = engine_for(db)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            cfg = Config(str(ROOT / 'alembic.ini'))
            cfg.set_main_option('script_location', str(ROOT / 'migrations').replace('%', '%%'))
            cfg.attributes['connection'] = conn
            command.upgrade(cfg, '0013_campaign_activation')
            conn.commit()
        discovery, audit, durable, qualification = services(engine)
        coordinator = CampaignCoordinator(engine, discovery, durable, qualification)
        run = queued(engine, stages=StageOptions(browser=True))
        coordinator.activate(run.id, confirmed=True)
        coordinator.advance(run.id)
        coordinator.advance(run.id)
        with engine.connect() as conn:
            before = list(conn.execute(text('SELECT * FROM campaign_children')).mappings())
        assert len(before) == 1 and before[0]['stage'] == 'http'
        reservations = coordinator.source.reservations(run.id)
    finally:
        engine.dispose()
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst:
        src.backup(dst)
    initialize(db)
    engine = engine_for(db)
    try:
        require_initialized(engine)
        discovery, audit, durable, qualification = services(engine)
        coordinator = CampaignCoordinator(engine, discovery, durable, qualification)
        with engine.connect() as conn:
            assert list(conn.execute(text('SELECT * FROM campaign_children')).mappings()) == before
            assert conn.exec_driver_sql('PRAGMA foreign_key_check').all() == []
            assert conn.exec_driver_sql('PRAGMA integrity_check').scalar_one() == 'ok'
        assert coordinator.source.reservations(run.id) == reservations
        with pytest.raises(IntegrityError, match='ownership is immutable'):
            with engine.begin() as conn:
                conn.execute(text("UPDATE campaign_children SET stage='browser'"))
        assert run_worker(engine, discovery, audit, once=True) == 1
        coordinator.advance(run.id)
        coordinator.advance(run.id)
        with engine.connect() as conn:
            assert set(conn.execute(text('SELECT stage FROM campaign_children')).scalars()) == {'http','browser'}
            assert conn.exec_driver_sql('PRAGMA foreign_key_check').all() == []
    finally:
        engine.dispose()
    with closing(sqlite3.connect(backup)) as conn:
        assert conn.execute('SELECT version_num FROM alembic_version').fetchone() == ('0013_campaign_activation',)
        assert conn.execute('SELECT count(*) FROM campaign_children').fetchone() == (1,)
