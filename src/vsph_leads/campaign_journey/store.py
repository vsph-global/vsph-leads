"""Local campaign persistence. No worker dispatch or external effects.

Queue insertion is internal; the public launch service activates it atomically.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from ..qualification.rules import approved_rules
from .configuration import CampaignDraftRequest, EffectiveCampaign, preview_campaign


Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]
RunStatus = Literal['queued', 'running', 'cancelling', 'recoverable', 'completed', 'partial', 'cancelled', 'failed']


class CampaignConflict(ValueError):
    pass


class CampaignInvalid(ValueError):
    pass


class DraftRead(BaseModel):
    id: str
    revision: int
    request: CampaignDraftRequest
    created_at: datetime
    updated_at: datetime


class QueueRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    draft_revision: int = Field(ge=1)
    confirmed: bool = False
    expected_knowledge_id: Id | None = None


class CampaignRunRead(BaseModel):
    id: str
    draft_id: str
    draft_revision: int
    config: EffectiveCampaign
    status: RunStatus
    stop_reason: str | None
    created_at: datetime
    updated_at: datetime
    deadline_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    source_run_id: str | None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _valid_draft(body: CampaignDraftRequest) -> CampaignDraftRequest:
    # Revalidate mutable nested request objects at the trust boundary.
    body = CampaignDraftRequest.model_validate_json(body.model_dump_json())
    plan = preview_campaign(body)
    if not plan.valid:
        raise CampaignInvalid('; '.join(plan.errors.values()) or 'Invalid campaign draft.')
    return body


def _read_draft(connection: Connection, draft_id: str) -> DraftRead:
    row = connection.execute(text('SELECT * FROM campaign_drafts WHERE id = :id'),
                             {'id': draft_id}).mappings().one_or_none()
    if row is None:
        raise LookupError('Campaign draft not found.')
    return DraftRead(id=row['id'], revision=row['revision'],
                     request=CampaignDraftRequest.model_validate_json(row['request_json']),
                     created_at=row['created_at'], updated_at=row['updated_at'])


def _run(row) -> CampaignRunRead:
    return CampaignRunRead(
        id=row['id'], draft_id=row['draft_id'], draft_revision=row['draft_revision'],
        config=EffectiveCampaign.model_validate_json(row['snapshot_json']),
        status=row['status'], stop_reason=row['stop_reason'], created_at=row['created_at'],
        updated_at=row['updated_at'], deadline_at=row['deadline_at'],
        started_at=row['started_at'], completed_at=row['completed_at'], source_run_id=row['source_run_id'])


class CampaignStore:
    def __init__(self, engine: Engine):
        self.engine = engine

    @contextmanager
    def _write(self):
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def create_draft(self, body: CampaignDraftRequest) -> DraftRead:
        body = _valid_draft(body)
        draft_id = str(uuid4())
        now = _now().isoformat()
        with self._write() as conn:
            conn.execute(text("""
                INSERT INTO campaign_drafts (id, revision, request_json, created_at, updated_at)
                VALUES (:id, 1, :request, :now, :now)
            """), dict(id=draft_id, request=body.model_dump_json(), now=now))
            return _read_draft(conn, draft_id)

    def get_draft(self, draft_id: str) -> DraftRead:
        with self.engine.connect() as conn:
            return _read_draft(conn, draft_id)

    def edit_draft(self, draft_id: str, expected_revision: int, body: CampaignDraftRequest) -> DraftRead:
        body = _valid_draft(body)
        if type(expected_revision) is not int or expected_revision < 1:
            raise CampaignConflict('A valid expected draft revision is required.')
        with self._write() as conn:
            existing = _read_draft(conn, draft_id)
            if existing.revision != expected_revision:
                raise CampaignConflict('Campaign draft has changed; reopen it before editing.')
            if existing.request == body:
                return existing
            conn.execute(text("""
                UPDATE campaign_drafts SET request_json = :request, revision = revision + 1,
                    updated_at = :now WHERE id = :id AND revision = :revision
            """), dict(request=body.model_dump_json(), now=_now().isoformat(),
                       id=draft_id, revision=expected_revision))
            return _read_draft(conn, draft_id)

    def list_drafts(self, limit: int = 20, offset: int = 0) -> tuple[list[DraftRead], int]:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid page bounds.')
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            total = conn.execute(text('SELECT count(*) FROM campaign_drafts')).scalar_one()
            ids = conn.execute(text("""
                SELECT id FROM campaign_drafts ORDER BY updated_at DESC, id ASC
                LIMIT :limit OFFSET :offset
            """), dict(limit=limit, offset=offset)).scalars().all()
            return [_read_draft(conn, id_) for id_ in ids], total

    def get_run(self, run_id: str) -> CampaignRunRead:
        with self.engine.connect() as conn:
            row = conn.execute(text('SELECT * FROM campaign_runs WHERE id = :id'),
                               {'id': run_id}).mappings().one_or_none()
            if row is None:
                raise LookupError('Campaign run not found.')
            return _run(row)

    def _record_queued_snapshot(self, draft_id: str, spec: QueueRequest) -> CampaignRunRead:
        with self._write() as conn:
            return self._queue_in_transaction(conn, draft_id, spec)

    def _queue_in_transaction(self, conn: Connection, draft_id: str, spec: QueueRequest, *, scheduled: bool = False) -> CampaignRunRead:
        """Freeze a confirmed snapshot inside the caller's serialized transaction."""
        if conn.engine is not self.engine or not conn.in_transaction():
            raise ValueError('Active campaign transaction required.')
        if not spec.confirmed:
            raise CampaignConflict('Explicit launch confirmation is required.')
        old = conn.execute(text("""
            SELECT * FROM campaign_runs WHERE draft_id = :id AND request_id = :request
        """), dict(id=draft_id, request=spec.request_id)).mappings().one_or_none()
        if old is not None:
            if old['draft_revision'] != spec.draft_revision:
                raise CampaignConflict('Launch key already belongs to a different draft revision.')
            existing = _run(old)
            rules = existing.config.qualification_rules
            if not scheduled and spec.expected_knowledge_id != (rules.id if rules else None):
                raise CampaignConflict('Launch key belongs to a different qualification version.')
            return existing
        draft = _read_draft(conn, draft_id)
        if draft.revision != spec.draft_revision:
            raise CampaignConflict('Campaign draft changed since confirmation.')
        plan = preview_campaign(draft.request)
        if not plan.valid or plan.effective is None or plan.effective.source_requests == 0:
            raise CampaignInvalid('Campaign configuration cannot be frozen for execution.')
        rules = approved_rules(conn)
        if not scheduled and spec.expected_knowledge_id != (rules.id if rules else None):
            raise CampaignConflict('Approved qualification rules changed; preview and confirm again.')
        if rules is not None:
            plan.effective = plan.effective.model_copy(update={'qualification_rules': rules,
                                                               'rubric_version': rules.rubric_version})
        now = _now()
        run_id = str(uuid5(NAMESPACE_URL, f'vsph:campaign-run:v1:{draft_id}:{spec.request_id}'))
        conn.execute(text("""
            INSERT INTO campaign_runs (id, draft_id, draft_revision, request_id, snapshot_json,
                status, created_at, updated_at, deadline_at)
            VALUES (:id, :draft, :revision, :request, :snapshot, 'queued', :now, :now, :deadline)
        """), dict(id=run_id, draft=draft_id, revision=draft.revision,
                   request=spec.request_id, snapshot=plan.effective.model_dump_json(),
                   now=now.isoformat(), deadline=(now + timedelta(seconds=plan.effective.campaign_seconds)).isoformat()))
        conn.execute(text("""
            INSERT INTO campaign_events (campaign_run_id, sequence, event_type, created_at, payload_json)
            VALUES (:id, 1, 'CAMPAIGN_QUEUED', :now, '{}')
        """), dict(id=run_id, now=now.isoformat()))
        row = conn.execute(text('SELECT * FROM campaign_runs WHERE id = :id'),
                           {'id': run_id}).mappings().one()
        return _run(row)
