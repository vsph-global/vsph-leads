"""Atomic recorded-discovery stage of the campaign coordinator.

This internal stage does not launch child jobs. It performs only bounded,
in-memory source replay within a short SQLite write transaction. A future
worker may call this stage, then advance the persisted candidate queue.
"""
import json
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from ..discovery.service import DiscoveryService
from ..discovery.source import POLICY_VERSION, SOURCE_ID, SourceRequest, SourceResult
from .budget import Allowance, Reservation, reserve, remaining
from .store import CampaignConflict, CampaignRunRead, CampaignStore, _run
from .fencing import ParentLease, check_lease


TERMINAL = frozenset(('completed', 'partial', 'cancelled', 'failed'))


class CampaignEvent(BaseModel):
    sequence: int
    event_type: str
    created_at: datetime
    payload: dict[str, Any]


class CandidateRead(BaseModel):
    company_id: str
    position: int
    status: str
    reason: str | None
    assessment_id: str | None


def append_event(conn: Connection, run_id: str, event_type: str, payload: dict[str, Any],
                 now: str) -> None:
    """Append within a serialized campaign write transaction."""
    seq = conn.execute(text("""
        SELECT coalesce(max(sequence), 0) + 1 FROM campaign_events WHERE campaign_run_id = :id
    """), {'id': run_id}).scalar_one()
    conn.execute(text("""
        INSERT INTO campaign_events (campaign_run_id, sequence, event_type, created_at, payload_json)
        VALUES (:id, :seq, :event, :now, :payload)
    """), dict(id=run_id, seq=seq, event=event_type, now=now,
               payload=json.dumps(payload, sort_keys=True)))


def _row(conn: Connection, run_id: str):
    row = conn.execute(text('SELECT * FROM campaign_runs WHERE id = :id'),
                       {'id': run_id}).mappings().one_or_none()
    if row is None:
        raise LookupError('Campaign run not found.')
    return row


def _terminate(conn: Connection, run_id: str, status: Literal['completed', 'partial', 'cancelled', 'failed'],
               reason: str, now: str) -> CampaignRunRead:
    conn.execute(text("""
        UPDATE campaign_runs SET status = :status, stop_reason = :reason,
            updated_at = :now, completed_at = :now, lease_owner = NULL, lease_expires_at = NULL
        WHERE id = :id
    """), dict(id=run_id, status=status, reason=reason, now=now))
    append_event(conn, run_id, 'CAMPAIGN_TERMINATED', dict(status=status, stop_reason=reason), now)
    return _run(_row(conn, run_id))


class CampaignDiscovery:
    def __init__(self, engine: Engine, discovery: DiscoveryService):
        if discovery.engine is not engine:
            raise ValueError('Campaign and discovery must share the same engine.')
        self.store = CampaignStore(engine)
        self.discovery = discovery

    def candidates(self, run_id: str) -> list[CandidateRead]:
        with self.store.engine.connect() as conn:
            _row(conn, run_id)
            rows = conn.execute(text("""
                SELECT company_id, position, status, reason, assessment_id
                FROM campaign_candidates WHERE campaign_run_id = :id ORDER BY position
            """), {'id': run_id}).mappings().all()
            return [CandidateRead.model_validate(dict(row)) for row in rows]

    def events(self, run_id: str, after: int = 0, limit: int = 200) -> list[CampaignEvent]:
        if not 0 <= after or not 1 <= limit <= 500:
            raise ValueError('Invalid event page bounds.')
        with self.store.engine.connect() as conn:
            _row(conn, run_id)
            rows = conn.execute(text("""
                SELECT * FROM campaign_events WHERE campaign_run_id = :id AND sequence > :after
                ORDER BY sequence LIMIT :limit
            """), dict(id=run_id, after=after, limit=limit)).mappings().all()
            return [CampaignEvent(sequence=r['sequence'], event_type=r['event_type'],
                                  created_at=r['created_at'], payload=json.loads(r['payload_json'])) for r in rows]

    def reservations(self, run_id: str) -> tuple[Reservation, ...]:
        with self.store.engine.connect() as conn:
            _row(conn, run_id)
            return self._reservations(conn, run_id)

    @staticmethod
    def _reservations(conn: Connection, run_id: str) -> tuple[Reservation, ...]:
        rows = conn.execute(text("""
            SELECT stage_id, reservation_json FROM campaign_reservations
            WHERE campaign_run_id = :id ORDER BY stage_id
        """), {'id': run_id}).mappings().all()
        records = tuple(Reservation.model_validate_json(row['reservation_json']) for row in rows)
        if any(row['stage_id'] != record.stage_id for row, record in zip(rows, records)):
            raise CampaignConflict('Reservation stage identity mismatch.')
        return records

    def advance_discovery(self, run_id: str, *, lease: ParentLease | None = None) -> CampaignRunRead:
        """Advance a queued, unleased run through source acquisition exactly once locally.

        If interrupted before commit, all local effects roll back together. The
        synthetic adapter may be replayed after rollback; no external calls occur.
        """
        with self.store._write() as conn:
            row = _row(conn, run_id)
            run = _run(row)
            if run.status in TERMINAL or run.source_run_id is not None:
                return run
            check_lease(conn, run_id, lease)
            if run.status != 'queued':
                raise CampaignConflict('Discovery requires a queued campaign.')
            now_dt = datetime.now(timezone.utc)
            now = now_dt.isoformat()
            if now_dt >= run.deadline_at:
                return _terminate(conn, run.id, 'partial', 'deadline_exceeded', now)
            config = run.config
            if config.source_id != SOURCE_ID or config.source_policy != POLICY_VERSION:
                return _terminate(conn, run.id, 'failed', 'source_policy_unavailable', now)
            if config.source_requests != 1:
                return _terminate(conn, run.id, 'partial', 'source_quota_exhausted', now)
            ledger = self._reservations(conn, run.id)
            allocation = Allowance(source_requests=1)
            pending = Reservation(stage_id='discovery', allocation=allocation)
            if any(r.stage_id == pending.stage_id for r in ledger):
                raise CampaignConflict('Unexpected discovery reservation without a source result.')
            reserve(config.campaign_limit, config.candidate_limit, ledger, pending)
            conn.execute(text("""
                INSERT INTO campaign_reservations (campaign_run_id, stage_id, reservation_json)
                VALUES (:id, :stage, :reservation)
            """), dict(id=run.id, stage=pending.stage_id, reservation=pending.model_dump_json()))
            conn.execute(text("""
                UPDATE campaign_runs SET status = 'running', started_at = coalesce(started_at, :now),
                    updated_at = :now WHERE id = :id
            """), dict(id=run.id, now=now))
            append_event(conn, run.id, 'CAMPAIGN_STARTED', {}, now)
            append_event(conn, run.id, 'DISCOVERY_STARTED', {'source_id': SOURCE_ID}, now)
            request = SourceRequest(
                source_id=config.source_id, query=config.query, city=config.city,
                industry=config.industry, candidate_limit=config.discovered_candidate_limit,
                request_limit=config.source_requests, confirmed=True,
            )
            result = self.discovery.discover_in_transaction(conn, request)
            self._validate_result(request, result)
            finished = datetime.now(timezone.utc).isoformat()
            # A returned synthetic response confirms the logical recorded-source usage,
            # including blocked/quota/error outcomes. This is not a live billing metric.
            usage = Allowance(source_requests=result.requests_used)
            settled = pending.settle(attempted=usage, confirmed=usage, ambiguous=Allowance())
            conn.execute(text("""
                UPDATE campaign_reservations SET reservation_json = :reservation
                WHERE campaign_run_id = :id AND stage_id = 'discovery'
            """), dict(id=run.id, reservation=settled.model_dump_json()))
            conn.execute(text("""
                UPDATE campaign_runs SET source_run_id = :source, updated_at = :now WHERE id = :id
            """), dict(id=run.id, source=result.run_id if result.requests_used else None, now=finished))
            for position, company_id in enumerate(result.company_ids):
                conn.execute(text("""
                    INSERT INTO campaign_candidates (campaign_run_id, company_id, position, status, created_at, updated_at)
                    VALUES (:id, :company, :position, 'pending', :now, :now)
                """), dict(id=run.id, company=company_id, position=position, now=finished))
                append_event(conn, run.id, 'CANDIDATE_DISCOVERED', {'company_id': company_id}, finished)
            append_event(conn, run.id, 'DISCOVERY_COMPLETED', {
                'source_run_id': result.run_id if result.requests_used else None,
                'source_status': result.status, 'discovered_observations': result.candidate_count,
                'unique_candidates': len(result.company_ids), 'next_cursor': result.next_cursor,
                'rejections': len(result.rejections),
            }, finished)
            append_event(conn, run.id, 'BUDGET_UPDATED', {
                'remaining': remaining(config.campaign_limit, (*ledger, settled)).model_dump(),
            }, finished)
            if result.company_ids:
                return _run(_row(conn, run.id))
            if result.status == 'empty':
                return _terminate(conn, run.id, 'completed', 'candidate_queue_exhausted', finished)
            if result.status in ('policy_denied', 'error'):
                return _terminate(conn, run.id, 'failed', 'source_' + result.status, finished)
            return _terminate(conn, run.id, 'partial', 'source_' + result.status, finished)

    @staticmethod
    def _validate_result(request: SourceRequest, result: SourceResult) -> None:
        if (result.source_id != request.source_id or result.policy_version != POLICY_VERSION
                or result.query != request.query or result.city != request.city
                or result.industry != request.industry or result.cursor != request.cursor
                or result.request_limit != request.request_limit
                or result.candidate_limit != request.candidate_limit
                or not 0 <= result.requests_used <= request.request_limit
                or not len(result.company_ids) <= result.candidate_count <= request.candidate_limit
                or len(set(result.company_ids)) != len(result.company_ids)
                or (result.company_ids and (result.requests_used == 0 or result.status not in ('ok', 'partial')))):
            raise CampaignConflict('Recorded source result does not match the frozen campaign scope.')

    def cancel_before_discovery(self, run_id: str) -> CampaignRunRead:
        """Only pre-discovery cancellation is supported at this intermediate seam."""
        with self.store._write() as conn:
            row = _row(conn, run_id)
            run = _run(row)
            if run.status in TERMINAL:
                return run
            check_lease(conn, run_id, None)
            if run.status != 'queued' or run.source_run_id is not None:
                raise CampaignConflict('Cancellation after discovery requires the integrated worker.')
            now = datetime.now(timezone.utc).isoformat()
            append_event(conn, run.id, 'CANCELLATION_REQUESTED', {}, now)
            return _terminate(conn, run.id, 'cancelled', 'cancelled_by_user', now)
