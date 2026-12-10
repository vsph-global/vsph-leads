"""SQLite persistence for drafts, runs, jobs and ordered run events."""
import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, or_, select, text, update
from sqlalchemy.engine import Engine
from pydantic import TypeAdapter

from .contracts import (TERMINAL_RUNS, AdaptiveCheckpoint, AdaptiveJobResult, BudgetUsage, Checkpoint, CheckpointValue,
                        ContactCheckpoint, ContactJobResult, ContactRunConfig, DraftRead,
                        EventBatch, EventRead, JobRead, JobResult, JobResultValue,
                        RunConfig, RunConfigValue, RunRead, RunStatus)

CONFIG = TypeAdapter(RunConfigValue)
CHECKPOINT = TypeAdapter(CheckpointValue)
RESULT = TypeAdapter(JobResultValue)


class AdaptiveCancelled(RuntimeError):
    """Cancellation won the atomic transition race."""


class StaleLease(RuntimeError):
    """A worker tried to write after its lease was reassigned."""


@dataclass(frozen=True)
class LeasedJob:
    job_id: str
    run_id: str
    company_id: str
    attempt: int
    fencing_token: int
    lease_owner: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _time(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


class RunStore:
    def __init__(self, engine: Engine):
        self.engine = engine
        meta = MetaData()
        self.drafts = Table('run_drafts', meta, autoload_with=engine)
        self.runs = Table('runs', meta, autoload_with=engine)
        self.jobs = Table('jobs', meta, autoload_with=engine)
        self.events = Table('run_events', meta, autoload_with=engine)

    @contextmanager
    def _begin(self, immediate: bool):
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE' if immediate else 'BEGIN')
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    # -- read models -------------------------------------------------------
    def _draft(self, row) -> DraftRead:
        return DraftRead(id=row.id, company_id=row.company_id,
                         created_at=_time(row.created_at),
                         config=CONFIG.validate_json(row.config_json))

    def _run(self, connection, run_id: str) -> RunRead | None:
        row = connection.execute(select(self.runs).where(self.runs.c.id == run_id)).one_or_none()
        if row is None:
            return None
        job = connection.execute(select(self.jobs).where(self.jobs.c.run_id == run_id)).one()
        checkpoint = (CHECKPOINT.validate_json(job.checkpoint_json)
                      if job.checkpoint_json else None)
        result = RESULT.validate_json(job.result_json) if job.result_json else None
        return RunRead(id=row.id, draft_id=row.draft_id, company_id=row.company_id,
                       config=CONFIG.validate_json(row.config_json),
                       status=row.status, stop_reason=row.stop_reason,
                       budget=BudgetUsage.model_validate_json(row.budget_json),
                       created_at=_time(row.created_at), started_at=_time(row.started_at),
                       completed_at=_time(row.completed_at), updated_at=_time(row.updated_at),
                       last_sequence=row.event_sequence,
                       job=JobRead(id=job.id, state=job.state, attempt=job.attempt,
                                   lease_owner=job.lease_owner,
                                   lease_expires_at=_time(job.lease_expires_at),
                                   checkpoint=checkpoint, result=result,
                                   stop_reason=job.stop_reason))

    def get_draft(self, draft_id: str) -> DraftRead | None:
        with self._begin(False) as connection:
            row = connection.execute(
                select(self.drafts).where(self.drafts.c.id == draft_id)).one_or_none()
            return None if row is None else self._draft(row)

    def list_drafts(self, company_id: str, limit: int = 20, offset: int = 0):
        query = select(self.drafts).where(self.drafts.c.company_id == company_id)
        with self._begin(False) as connection:
            total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            rows = connection.execute(query.order_by(self.drafts.c.created_at.desc(),
                                                     self.drafts.c.id).limit(limit).offset(offset)).all()
        return [self._draft(row) for row in rows], total

    def get_run(self, run_id: str) -> RunRead | None:
        with self._begin(False) as connection:
            return self._run(connection, run_id)

    def list_runs(self, company_id: str, limit: int = 20, offset: int = 0):
        query = select(self.runs.c.id).where(self.runs.c.company_id == company_id)
        with self._begin(False) as connection:
            total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            ids = connection.execute(query.order_by(self.runs.c.created_at.desc(),
                                                    self.runs.c.id).limit(limit).offset(offset)).scalars().all()
            return [self._run(connection, run_id) for run_id in ids], total

    def events_since(self, run_id: str, after: int, limit: int = 500) -> EventBatch | None:
        with self._begin(False) as connection:
            status = connection.execute(
                select(self.runs.c.status).where(self.runs.c.id == run_id)).scalar_one_or_none()
            if status is None:
                return None
            rows = connection.execute(
                select(self.events).where(self.events.c.run_id == run_id,
                                          self.events.c.sequence > after)
                .order_by(self.events.c.sequence).limit(limit)).all()
        items = [EventRead(event_id=row.id, sequence=row.sequence, event_type=row.event_type,
                           job_id=row.job_id, attempt=row.attempt,
                           created_at=_time(row.created_at),
                           payload=json.loads(row.payload_json)) for row in rows]
        return EventBatch(items=items, status=status, terminal=status in TERMINAL_RUNS)

    # -- writes ------------------------------------------------------------
    def append_event(self, connection, run_id: str, event_type: str, job_id: str | None = None,
                     attempt: int | None = None, payload: dict[str, Any] | None = None,
                     now: datetime | None = None) -> int:
        now = now or _now()
        sequence = connection.execute(
            select(self.runs.c.event_sequence).where(self.runs.c.id == run_id)).scalar_one() + 1
        connection.execute(update(self.runs).where(self.runs.c.id == run_id)
                           .values(event_sequence=sequence, updated_at=_iso(now)))
        connection.execute(self.events.insert().values(
            id=str(uuid5(NAMESPACE_URL, f'vsph:run-event:v1:{run_id}:{sequence}')),
            run_id=run_id, sequence=sequence, event_type=event_type, job_id=job_id,
            attempt=attempt, payload_json=json.dumps(payload or {}, separators=(',', ':'),
                                                     sort_keys=True), created_at=_iso(now)))
        return sequence

    def insert_draft(self, draft_id: str, company_id: str, skill_id: str, skill_version: int,
                     schema_version: int, config_json: str, created: datetime) -> bool:
        with self._begin(True) as connection:
            if connection.execute(select(self.drafts.c.id)
                                  .where(self.drafts.c.id == draft_id)).scalar_one_or_none():
                return False
            connection.execute(self.drafts.insert().values(
                id=draft_id, company_id=company_id, skill_id=skill_id,
                skill_version=skill_version, schema_version=schema_version,
                config_json=config_json, created_at=_iso(created)))
            return True

    def create_run(self, run_id: str, draft_id: str, company_id: str, config_json: str,
                   job_id: str, created: datetime) -> bool:
        with self._begin(True) as connection:
            return self.create_run_in_transaction(connection, run_id, draft_id, company_id,
                                                  config_json, job_id, created)

    def create_run_in_transaction(self, connection, run_id: str, draft_id: str, company_id: str,
                                  config_json: str, job_id: str, created: datetime) -> bool:
        """Insert a run and its first job/event inside a caller-owned immediate transaction."""
        if not connection.in_transaction() or connection.engine is not self.engine:
            raise ValueError('An active transaction on the run engine is required.')
        if connection.execute(select(self.runs.c.id)
                              .where(self.runs.c.id == run_id)).scalar_one_or_none():
            return False
        stamp = _iso(created)
        connection.execute(self.runs.insert().values(
            id=run_id, draft_id=draft_id, company_id=company_id, config_json=config_json,
            status='queued', stop_reason=None,
            budget_json=BudgetUsage().model_dump_json(),
            event_sequence=0, created_at=stamp, started_at=None, completed_at=None,
            updated_at=stamp))
        connection.execute(self.jobs.insert().values(
            id=job_id, run_id=run_id, company_id=company_id, state='queued', attempt=0,
            lease_owner=None, lease_expires_at=None, fencing_token=0,
            checkpoint_json=None, result_json=None, stop_reason=None,
            created_at=stamp, updated_at=stamp))
        self.append_event(connection, run_id, 'RUN_QUEUED', job_id=job_id,
                          payload={'status': 'queued'}, now=created)
        return True

    def request_cancel(self, run_id: str, now: datetime | None = None) -> RunRead | None:
        with self._begin(True) as connection:
            return self.request_cancel_in_transaction(connection, run_id, now)

    def request_cancel_in_transaction(self, connection, run_id: str,
                                      now: datetime | None = None) -> RunRead | None:
        if not connection.in_transaction() or connection.engine is not self.engine:
            raise ValueError('An active transaction on the run engine is required.')
        now = now or _now()
        run = connection.execute(select(self.runs).where(self.runs.c.id == run_id)).one_or_none()
        if run is None:
            return None
        if run.status in TERMINAL_RUNS:
            return self._run(connection, run_id)
        job = connection.execute(select(self.jobs).where(self.jobs.c.run_id == run_id)).one()
        if run.status == 'queued' and job.state == 'queued':
            connection.execute(update(self.runs).where(self.runs.c.id == run_id).values(
                status='cancelled', stop_reason='cancelled_by_user',
                completed_at=_iso(now), updated_at=_iso(now)))
            connection.execute(update(self.jobs).where(self.jobs.c.id == job.id).values(
                state='cancelled', stop_reason='cancelled_by_user', updated_at=_iso(now)))
            self.append_event(connection, run_id, 'RUN_CANCELLING', job_id=job.id,
                              attempt=0, payload={'requested': True}, now=now)
            self.append_event(connection, run_id, 'RUN_TERMINATED', job_id=job.id,
                              attempt=0, payload={'status': 'cancelled',
                                                  'stop_reason': 'cancelled_by_user'}, now=now)
        elif run.status != 'cancelling':
            connection.execute(update(self.runs).where(self.runs.c.id == run_id).values(
                status='cancelling', stop_reason='cancelled_by_user', updated_at=_iso(now)))
            self.append_event(connection, run_id, 'RUN_CANCELLING', job_id=job.id,
                              attempt=job.attempt, payload={'requested': True}, now=now)
        return self._run(connection, run_id)

    # -- worker operations -------------------------------------------------
    def reconcile(self, now: datetime | None = None) -> int:
        now = now or _now()
        stamp = _iso(now)
        with self._begin(True) as connection:
            stale = connection.execute(select(self.jobs).where(
                self.jobs.c.state == 'running',
                or_(self.jobs.c.lease_expires_at.is_(None),
                    self.jobs.c.lease_expires_at <= stamp))).all()
            for job in stale:
                connection.execute(update(self.jobs).where(self.jobs.c.id == job.id).values(
                    state='recoverable', lease_owner=None, lease_expires_at=None,
                    updated_at=stamp))
                connection.execute(update(self.runs).where(
                    self.runs.c.id == job.run_id, self.runs.c.status == 'running')
                    .values(status='recoverable', updated_at=stamp))
                self.append_event(connection, job.run_id, 'RUN_RECOVERABLE', job_id=job.id,
                                  attempt=job.attempt,
                                  payload={'reason': 'lease_expired'}, now=now)
            return len(stale)

    def lease(self, owner: str, lease_seconds: int,
              now: datetime | None = None) -> LeasedJob | None:
        now = now or _now()
        stamp = _iso(now)
        expires = _iso(now + timedelta(seconds=lease_seconds))
        j, r = self.jobs.c, self.runs.c
        with self._begin(True) as connection:
            row = connection.execute(
                select(j.id, j.run_id, j.company_id, j.attempt, j.fencing_token,
                       r.status.label('run_status'))
                .select_from(self.jobs.join(self.runs, j.run_id == r.id))
                .where(j.state.in_(('queued', 'recoverable')),
                       r.status.notin_(tuple(TERMINAL_RUNS)))
                .order_by(j.created_at, j.id).limit(1)).one_or_none()
            if row is None:
                return None
            attempt = row.attempt + 1
            token = row.fencing_token + 1
            claimed = connection.execute(
                update(self.jobs).where(self.jobs.c.id == row.id,
                                        self.jobs.c.state.in_(('queued', 'recoverable')))
                .values(state='running', attempt=attempt, lease_owner=owner,
                        lease_expires_at=expires, fencing_token=token, updated_at=stamp))
            if claimed.rowcount != 1:
                return None
            if row.run_status == 'queued':
                connection.execute(update(self.runs).where(self.runs.c.id == row.run_id).values(
                    status='running', started_at=func.coalesce(self.runs.c.started_at, stamp),
                    updated_at=stamp))
                self.append_event(connection, row.run_id, 'RUN_STARTED', job_id=row.id,
                                  attempt=attempt, payload={'status': 'running'}, now=now)
            elif row.run_status == 'recoverable':
                connection.execute(update(self.runs).where(self.runs.c.id == row.run_id)
                                   .values(status='running', updated_at=stamp))
                self.append_event(connection, row.run_id, 'RECOVERY_STARTED', job_id=row.id,
                                  attempt=attempt, payload={'status': 'running'}, now=now)
            self.append_event(connection, row.run_id, 'JOB_LEASED', job_id=row.id,
                              attempt=attempt,
                              payload={'lease_seconds': lease_seconds}, now=now)
            return LeasedJob(job_id=row.id, run_id=row.run_id, company_id=row.company_id,
                             attempt=attempt, fencing_token=token, lease_owner=owner)

    def _fence(self, connection, leased: LeasedJob, now: datetime) -> None:
        fenced = connection.execute(
            update(self.jobs).where(self.jobs.c.id == leased.job_id,
                                    self.jobs.c.state == 'running',
                                    self.jobs.c.lease_owner == leased.lease_owner,
                                    self.jobs.c.fencing_token == leased.fencing_token,
                                    self.jobs.c.lease_expires_at > _iso(now))
            .values(updated_at=_iso(now)))
        if fenced.rowcount != 1:
            raise StaleLease('Job lease is no longer held by this worker')

    def _campaign_effect_permitted(self, connection, leased: LeasedJob, now: datetime) -> bool:
        """Recheck owned parent status and deadline at the last pre-effect seam."""
        row = connection.execute(text("""
            SELECT r.status,r.deadline_at,r.snapshot_json,c.started_at,c.status AS candidate_status
            FROM campaign_children l JOIN campaign_runs r ON r.id=l.campaign_run_id
            JOIN campaign_candidates c ON c.campaign_run_id=l.campaign_run_id AND c.company_id=l.company_id
            WHERE l.child_run_id=:id
        """), {'id': leased.run_id}).mappings().one_or_none()
        if row is None:
            return True  # Existing independent durable runs are unchanged.
        seconds = json.loads(row['snapshot_json'])['candidate_seconds']
        expired = (datetime.fromisoformat(row['deadline_at']) <= now
                   or row['started_at'] is None
                   or datetime.fromisoformat(row['started_at']) + timedelta(seconds=seconds) <= now)
        if expired or row['status'] != 'running' or row['candidate_status'] != 'running':
            self.request_cancel_in_transaction(connection, leased.run_id, now)
            return False
        return True

    def effect_guard(self, leased: LeasedJob) -> bool:
        with self._begin(True) as connection:
            now = _now()
            self._fence(connection, leased, now)
            if not self._campaign_effect_permitted(connection, leased, now):
                return False
            current = self._run(connection, leased.run_id)
            return current is not None and current.status != 'cancelling'

    def browser_dispatch_guard(self, leased: LeasedJob, expected: CheckpointValue) -> bool:
        """Fence a bounded browser effect and extend only its own job lease."""
        with self._begin(True) as connection:
            now = _now()
            self._fence(connection, leased, now)
            current = self._run(connection, leased.run_id)
            if current is None or current.job.checkpoint != expected:
                raise StaleLease('Browser intent changed')
            if current.status == 'cancelling' or not self._campaign_effect_permitted(connection, leased, now):
                return False
            if current.config.handler != 'synthetic_browser_audit_v1':
                raise ValueError('Browser lease extension requires browser job')
            # Capture wall timeout 45s, termination/cleanup and SQLite writes.
            connection.execute(update(self.jobs).where(self.jobs.c.id == leased.job_id)
                               .values(lease_expires_at=_iso(now + timedelta(seconds=90))))
            return True

    def adaptive_dispatch_guard(self, leased: LeasedJob, expected: AdaptiveCheckpoint) -> None:
        """Fence and compare persisted intent immediately before a mock/read effect."""
        # Commit any cancellation request before raising the adaptive cancellation signal.
        with self._begin(True) as connection:
            now = _now()
            self._fence(connection, leased, now)
            current = self._run(connection, leased.run_id)
            if current is None or current.job.checkpoint != expected:
                raise StaleLease('Adaptive intent changed')
            permitted = current.status != 'cancelling' and self._campaign_effect_permitted(connection, leased, now)
        if not permitted:
            raise AdaptiveCancelled()

    def advance_adaptive(self, leased: LeasedJob, expected: AdaptiveCheckpoint | None,
                         checkpoint: AdaptiveCheckpoint, budget: BudgetUsage,
                         events: list[tuple[str, dict]],
                         result: AdaptiveJobResult | None = None) -> None:
        """Commit checkpoint, usage, trace and optional terminal result atomically."""
        with self._begin(True) as connection:
            now = _now()
            stamp = _iso(now)
            self._fence(connection, leased, now)
            current = self._run(connection, leased.run_id)
            if current is None or current.job.checkpoint != expected:
                raise StaleLease('Adaptive checkpoint changed')
            cancelled = checkpoint.adaptive_state.reason == 'cancelled_by_user'
            if current.status == 'cancelling' and not cancelled:
                raise AdaptiveCancelled()
            if cancelled and current.status != 'cancelling':
                raise ValueError('Cancellation was not requested')
            state = checkpoint.adaptive_state
            if (budget.model_decisions != state.model.attempted or budget.tool_calls != state.tool.attempted
                    or budget.http_requests != 0 or budget.model_decisions > current.config.limits.model_decisions
                    or budget.tool_calls > current.config.limits.tool_calls):
                raise ValueError('Invalid adaptive usage')
            if (state.phase == 'stopped') != (result is not None):
                raise ValueError('Terminal state and result must commit together')
            job_values = {'checkpoint_json': checkpoint.model_dump_json(), 'updated_at': stamp}
            run_values = {'budget_json': budget.model_dump_json(), 'updated_at': stamp}
            if result is not None:
                run_status = 'cancelled' if cancelled else ('failed' if result.outcome == 'error' else result.outcome)
                job_status = 'cancelled' if cancelled else ('failed' if run_status == 'failed' else 'succeeded')
                job_values.update(state=job_status, stop_reason=state.reason, result_json=result.model_dump_json(),
                                  lease_owner=None, lease_expires_at=None)
                run_values.update(status=run_status, stop_reason=state.reason, completed_at=stamp)
                events = [*events, ('JOB_TERMINATED', {'status': job_status}),
                          ('RUN_TERMINATED', {'status': run_status, 'stop_reason': state.reason})]
            connection.execute(update(self.jobs).where(self.jobs.c.id == leased.job_id).values(**job_values))
            connection.execute(update(self.runs).where(self.runs.c.id == leased.run_id).values(**run_values))
            self.append_event(connection, leased.run_id, 'CHECKPOINT_SAVED', job_id=leased.job_id,
                              attempt=leased.attempt, payload={'phase': state.phase,
                                  'model_attempted': state.model.attempted, 'tool_attempted': state.tool.attempted,
                                  'model_confirmed': state.model.confirmed, 'model_ambiguous': state.model.ambiguous,
                                  'tool_confirmed': state.tool.confirmed, 'tool_ambiguous': state.tool.ambiguous}, now=now)
            for event_type, payload in events:
                self.append_event(connection, leased.run_id, event_type, job_id=leased.job_id,
                                  attempt=leased.attempt, payload=payload, now=now)

    def save_checkpoint(self, leased: LeasedJob, checkpoint: CheckpointValue,
                        now: datetime | None = None) -> None:
        now = now or _now()
        payload = checkpoint.model_dump(exclude_none=True)
        with self._begin(True) as connection:
            self._fence(connection, leased, now)
            connection.execute(update(self.jobs).where(self.jobs.c.id == leased.job_id)
                               .values(checkpoint_json=checkpoint.model_dump_json()))
            self.append_event(connection, leased.run_id, 'CHECKPOINT_SAVED',
                              job_id=leased.job_id, attempt=leased.attempt,
                              payload=payload, now=now)

    def tool_event(self, leased: LeasedJob, event_type: str,
                   payload: dict[str, Any] | None = None,
                   now: datetime | None = None) -> None:
        now = now or _now()
        with self._begin(True) as connection:
            self._fence(connection, leased, now)
            self.append_event(connection, leased.run_id, event_type, job_id=leased.job_id,
                              attempt=leased.attempt, payload=payload, now=now)

    def finish(self, leased: LeasedJob, job_state: str, run_status: str, stop_reason: str,
               result: JobResultValue | None, budget: BudgetUsage, events: list[tuple[str, dict]],
               now: datetime | None = None, *, honor_cancel: bool = False) -> None:
        now = now or _now()
        stamp = _iso(now)
        with self._begin(True) as connection:
            if honor_cancel:
                status = connection.execute(select(self.runs.c.status).where(
                    self.runs.c.id == leased.run_id)).scalar_one()
                if status == 'cancelling':
                    job_state = run_status = 'cancelled'
                    stop_reason = 'cancelled_by_user'
                    events = [(kind, payload) for kind, payload in events
                              if kind not in ('JOB_TERMINATED', 'RUN_TERMINATED')]
                    events += [('JOB_TERMINATED', {'status': 'cancelled'}),
                               ('RUN_TERMINATED', {'status': 'cancelled', 'stop_reason': stop_reason})]
            finished = connection.execute(
                update(self.jobs).where(self.jobs.c.id == leased.job_id,
                                        self.jobs.c.state == 'running',
                                        self.jobs.c.lease_owner == leased.lease_owner,
                                        self.jobs.c.fencing_token == leased.fencing_token,
                                        self.jobs.c.lease_expires_at > stamp)
                .values(state=job_state, stop_reason=stop_reason,
                        result_json=None if result is None else result.model_dump_json(),
                        lease_owner=None, lease_expires_at=None, updated_at=stamp))
            if finished.rowcount != 1:
                raise StaleLease('Job lease is no longer held by this worker')
            connection.execute(update(self.runs).where(self.runs.c.id == leased.run_id).values(
                status=run_status, stop_reason=stop_reason,
                budget_json=budget.model_dump_json(), completed_at=stamp, updated_at=stamp))
            for event_type, payload in events:
                self.append_event(connection, leased.run_id, event_type,
                                  job_id=leased.job_id, attempt=leased.attempt,
                                  payload=payload, now=now)

    def cancel_leased(self, leased: LeasedJob, now: datetime | None = None) -> None:
        now = now or _now()
        stamp = _iso(now)
        with self._begin(True) as connection:
            self._fence(connection, leased, now)
            connection.execute(update(self.jobs).where(self.jobs.c.id == leased.job_id).values(
                state='cancelled', stop_reason='cancelled_by_user', lease_owner=None,
                lease_expires_at=None, updated_at=stamp))
            connection.execute(update(self.runs).where(self.runs.c.id == leased.run_id).values(
                status='cancelled', stop_reason='cancelled_by_user',
                completed_at=stamp, updated_at=stamp))
            self.append_event(connection, leased.run_id, 'JOB_TERMINATED',
                              job_id=leased.job_id, attempt=leased.attempt,
                              payload={'status': 'cancelled'}, now=now)
            self.append_event(connection, leased.run_id, 'RUN_TERMINATED',
                              job_id=leased.job_id, attempt=leased.attempt,
                              payload={'status': 'cancelled',
                                       'stop_reason': 'cancelled_by_user'}, now=now)
