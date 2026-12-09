"""Real recorded-source discovery, transaction recovery and event replay."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vsph_leads.campaign_journey.configuration import CampaignDraftRequest
from vsph_leads.campaign_journey.discovery_stage import CampaignDiscovery
from vsph_leads.campaign_journey.store import CampaignStore, QueueRequest
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.skill_draft.registry import DraftRequest


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / 'discovery-campaign.sqlite3'
    initialize(path)
    engine = engine_for(path)
    try:
        yield engine, CampaignStore(engine), CampaignDiscovery(engine, DiscoveryService(engine))
    finally:
        engine.dispose()


def queued(store, query='forge', **overrides):
    body = CampaignDraftRequest(
        name='Synthetic campaign', skill=DraftRequest(
            schema_version=1, skill_id='opportunity_finder', skill_version=1,
            inputs={'query': query, 'candidate_limit': 4}),
        **overrides)
    draft = store.create_draft(body)
    return store._record_queued_snapshot(draft.id, QueueRequest(
        request_id='start', draft_revision=1, confirmed=True))


def test_actual_recorded_discovery_deduplicates_candidates_and_replays_events(workspace):
    engine, store, stage = workspace
    run = queued(store)
    assert [e.event_type for e in stage.events(run.id)] == ['CAMPAIGN_QUEUED']
    result = stage.advance_discovery(run.id)
    assert result.status == 'running' and result.source_run_id is not None
    candidates = stage.candidates(run.id)
    assert len(candidates) == 2
    assert len({c.company_id for c in candidates}) == 2
    assert [c.position for c in candidates] == [0, 1]
    assert all(c.status == 'pending' for c in candidates)
    events = stage.events(run.id)
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))
    complete = next(e for e in events if e.event_type == 'DISCOVERY_COMPLETED')
    assert complete.payload['discovered_observations'] == 3
    assert complete.payload['unique_candidates'] == 2
    assert stage.events(run.id, after=complete.sequence) == [
        e for e in events if e.sequence > complete.sequence]
    ledger = stage.reservations(run.id)
    assert len(ledger) == 1 and ledger[0].confirmed.source_requests == 1
    assert stage.advance_discovery(run.id) == result
    assert stage.events(run.id) == events
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM source_runs')).scalar_one() == 1
        assert conn.execute(text('SELECT count(*) FROM source_observations')).scalar_one() == 3


def test_discovery_and_candidate_insert_rollback_together(workspace):
    engine, store, stage = workspace
    run = queued(store)
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TRIGGER test_reject_campaign_candidate BEFORE INSERT ON campaign_candidates
            BEGIN SELECT RAISE(ABORT, 'synthetic candidate failure'); END
        """)
    with pytest.raises(IntegrityError, match='synthetic candidate failure'):
        stage.advance_discovery(run.id)
    assert store.get_run(run.id) == run
    assert stage.candidates(run.id) == []
    assert stage.reservations(run.id) == ()
    assert [e.event_type for e in stage.events(run.id)] == ['CAMPAIGN_QUEUED']
    with engine.begin() as conn:
        for table in ('source_runs', 'source_observations', 'source_records', 'companies'):
            assert conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() == 0
        conn.exec_driver_sql('DROP TRIGGER test_reject_campaign_candidate')
    stage.advance_discovery(run.id)
    assert len(stage.candidates(run.id)) == 2


def test_concurrent_and_restarted_discovery_reuses_committed_queue(workspace):
    engine, store, stage = workspace
    run = queued(store)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: stage.advance_discovery(run.id), range(4)))
    assert all(result == results[0] for result in results)
    restarted = CampaignDiscovery(engine, DiscoveryService(engine))
    assert restarted.advance_discovery(run.id) == results[0]
    assert len(restarted.reservations(run.id)) == 1
    assert len(restarted.candidates(run.id)) == 2
    assert sum(e.event_type == 'DISCOVERY_STARTED' for e in restarted.events(run.id)) == 1


@pytest.mark.parametrize(('query', 'status', 'reason'), [
    ('empty', 'completed', 'candidate_queue_exhausted'),
    ('blocked', 'partial', 'source_blocked'),
    ('quota', 'partial', 'source_quota_exhausted'),
    ('error', 'failed', 'source_error'),
])
def test_empty_blocked_quota_and_error_are_distinct(workspace, query, status, reason):
    _, store, stage = workspace
    run = queued(store, query)
    result = stage.advance_discovery(run.id)
    assert result.status == status and result.stop_reason == reason
    assert stage.candidates(run.id) == []
    assert result.source_run_id is not None
    assert stage.reservations(run.id)[0].confirmed.source_requests == 1
    assert stage.events(run.id)[-1].event_type == 'CAMPAIGN_TERMINATED'
    assert stage.advance_discovery(run.id) == result


def test_pre_discovery_cancel_never_acquires_source(workspace):
    engine, store, stage = workspace
    run = queued(store)
    result = stage.cancel_before_discovery(run.id)
    assert result.status == 'cancelled' and result.stop_reason == 'cancelled_by_user'
    assert stage.advance_discovery(run.id) == result
    assert stage.reservations(run.id) == ()
    assert [e.event_type for e in stage.events(run.id)] == [
        'CAMPAIGN_QUEUED', 'CANCELLATION_REQUESTED', 'CAMPAIGN_TERMINATED']
    with engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM source_runs')).scalar_one() == 0


def test_expired_campaign_does_not_acquire_source(workspace, monkeypatch):
    from vsph_leads.campaign_journey import discovery_stage
    _, store, stage = workspace
    run = queued(store, campaign_seconds=1, candidate_seconds=1)
    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return run.deadline_at + timedelta(seconds=1)
    monkeypatch.setattr(discovery_stage, 'datetime', Later)
    result = stage.advance_discovery(run.id)
    assert result.status == 'partial' and result.stop_reason == 'deadline_exceeded'
    assert stage.reservations(run.id) == ()
    assert stage.candidates(run.id) == []


def test_campaign_events_cannot_be_rewritten(workspace):
    engine, store, stage = workspace
    run = queued(store)
    with pytest.raises(IntegrityError, match='append-only'):
        with engine.begin() as conn:
            conn.execute(text("UPDATE campaign_events SET payload_json = '{}' WHERE campaign_run_id = :id"),
                         {'id': run.id})
    assert stage.events(run.id)[0].event_type == 'CAMPAIGN_QUEUED'
