"""Public local campaign application service; CLI and API share this boundary."""
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from ..discovery.service import DiscoveryService
from ..durable_run.contracts import RunRead
from ..durable_run.service import DurableRunService
from ..qualification.contracts import OpportunityRead
from ..qualification.service import QualificationService
from ..qualification.rules import approved_rules
from .budget import Allowance, Reservation, remaining
from .configuration import CampaignDraftRequest, CampaignPreview, preview_campaign
from .coordinator import CampaignCoordinator
from .discovery_stage import CampaignEvent, CandidateRead, TERMINAL, _row
from .store import (CampaignConflict, CampaignRunRead, DraftRead, Id, QueueRequest,
                    _run, _read_draft, _valid_draft)


class DraftEdit(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    expected_revision: int = Field(ge=1)
    request: CampaignDraftRequest


class SkillLaunch(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    confirmed: bool = False
    request: CampaignDraftRequest
    expected_knowledge_id: Id | None = None


class DraftPage(BaseModel):
    items: list[DraftRead]
    total: int
    limit: int
    offset: int


class RunPage(BaseModel):
    items: list[CampaignRunRead]
    total: int
    limit: int
    offset: int


class CampaignCandidate(BaseModel):
    candidate: CandidateRead
    business_name: str | None
    children: list[RunRead]
    assessment: OpportunityRead | None


class CampaignDetail(BaseModel):
    run: CampaignRunRead
    candidates: list[CampaignCandidate]
    ranked: list[OpportunityRead]
    reservations: tuple[Reservation, ...]
    remaining: Allowance
    last_sequence: int
    terminal: bool


class EventBatch(BaseModel):
    items: list[CampaignEvent]
    terminal: bool
    last_sequence: int


class CampaignService:
    def __init__(self, engine: Engine, discovery: DiscoveryService,
                 durable: DurableRunService, qualification: QualificationService):
        self.coordinator = CampaignCoordinator(engine, discovery, durable, qualification)
        self.store = self.coordinator.store
        self.discovery = discovery
        self.durable = durable

    def preview(self, request: CampaignDraftRequest) -> CampaignPreview:
        plan = preview_campaign(request)
        if plan.valid and plan.effective is not None:
            with self.store.engine.connect() as conn:
                rules = approved_rules(conn)
            if rules is not None:
                plan.effective = plan.effective.model_copy(update={'qualification_rules': rules,
                                                                   'rubric_version': rules.rubric_version})
        return plan

    def launch(self, draft_id: str, spec: QueueRequest) -> CampaignRunRead:
        # Both queue and activation commit together, including on idempotent replay.
        with self.store._write() as conn:
            return self.launch_in_transaction(conn, draft_id, spec)

    def launch_in_transaction(self, conn: Connection, draft_id: str,
                              spec: QueueRequest, *, scheduled: bool = False) -> CampaignRunRead:
        """Launch through the normal confirmation and activation path in a caller-owned transaction."""
        run = self.store._queue_in_transaction(conn, draft_id, spec, scheduled=scheduled)
        return self.coordinator._activate_in_transaction(conn, run.id)

    def launch_skill(self, spec: SkillLaunch) -> CampaignRunRead:
        if spec.confirmed is not True:
            raise CampaignConflict('Explicit launch confirmation is required.')
        request = _valid_draft(spec.request)
        # The request ID identifies this direct launch, including the frozen draft.
        # Reuse with changed inputs is a conflict, not a new campaign.
        draft_id = str(uuid5(NAMESPACE_URL, 'vsph:campaign-skill-launch:v1:' + spec.request_id))
        with self.store._write() as conn:
            exists = conn.execute(text('SELECT 1 FROM campaign_drafts WHERE id=:id'),
                                  {'id': draft_id}).scalar_one_or_none()
            if exists:
                # A direct-launch replay must remain bound to its original revision.
                old = conn.execute(text("""
                    SELECT * FROM campaign_runs WHERE draft_id=:id AND request_id=:key
                """), dict(id=draft_id, key=spec.request_id)).mappings().one_or_none()
                if old is None or request != _read_draft(conn, draft_id).request:
                    raise CampaignConflict('Direct launch key belongs to a different configuration.')
            else:
                now = datetime.now(timezone.utc).isoformat()
                conn.execute(text("""
                    INSERT INTO campaign_drafts(id,revision,request_json,created_at,updated_at)
                    VALUES(:id,1,:request,:now,:now)
                """), dict(id=draft_id, request=request.model_dump_json(), now=now))
            run = self.store._queue_in_transaction(conn, draft_id, QueueRequest(
                request_id=spec.request_id, draft_revision=1, confirmed=True,
                expected_knowledge_id=spec.expected_knowledge_id))
            return self.coordinator._activate_in_transaction(conn, run.id)

    def list_drafts(self, limit=20, offset=0) -> DraftPage:
        items, total = self.store.list_drafts(limit, offset)
        return DraftPage(items=items, total=total, limit=limit, offset=offset)

    def list_runs(self, limit=20, offset=0) -> RunPage:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid page bounds.')
        with self.store.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            total = conn.execute(text("""
                SELECT count(*) FROM campaign_runs r JOIN campaign_activations a ON a.campaign_run_id=r.id
            """)).scalar_one()
            rows = conn.execute(text("""
                SELECT r.* FROM campaign_runs r JOIN campaign_activations a ON a.campaign_run_id=r.id
                ORDER BY r.created_at DESC,r.id LIMIT :limit OFFSET :offset
            """), dict(limit=limit, offset=offset)).mappings()
            return RunPage(items=[_run(r) for r in rows], total=total, limit=limit, offset=offset)

    @staticmethod
    def _active(conn, run_id):
        run = _run(_row(conn, run_id))
        if conn.execute(text('SELECT 1 FROM campaign_activations WHERE campaign_run_id=:id'),
                        {'id': run_id}).scalar_one_or_none() is None:
            raise LookupError('Campaign run not found.')
        return run

    def detail(self, run_id: str) -> CampaignDetail:
        with self.store.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            run = self._active(conn, run_id)
            rows = conn.execute(text("""
                SELECT company_id,position,status,reason,assessment_id FROM campaign_candidates
                WHERE campaign_run_id=:id ORDER BY position
            """), {'id': run_id}).mappings().all()
            candidates = []
            for row in rows:
                candidate = CandidateRead.model_validate(dict(row))
                company_row = conn.execute(self.discovery.companies.select().where(
                    self.discovery.companies.c.id == candidate.company_id)).one_or_none()
                company = self.discovery._read(conn, company_row) if company_row else None
                links = conn.execute(text("""
                    SELECT * FROM campaign_children WHERE campaign_run_id=:id AND company_id=:company
                    ORDER BY created_at,stage
                """), dict(id=run_id, company=candidate.company_id)).mappings().all()
                children = [self.coordinator.children._child(conn, link) for link in links]
                assessment = None
                if candidate.assessment_id:
                    raw = conn.execute(text("""
                        SELECT snapshot_json FROM opportunity_assessments WHERE id=:assessment AND company_id=:company
                    """), dict(assessment=candidate.assessment_id, company=candidate.company_id)).scalar_one()
                    assessment = OpportunityRead.model_validate_json(raw)
                    if (assessment.assessment_id != candidate.assessment_id
                            or assessment.company_id != candidate.company_id):
                        raise CampaignConflict('Campaign assessment scope mismatch.')
                candidates.append(CampaignCandidate(candidate=candidate,
                    business_name=company.business_name if company else None, children=children,
                    assessment=assessment))
            # Same canonical ordering as qualification.page, but select only
            # immutable assessment IDs associated with this campaign.
            ranked = [OpportunityRead.model_validate_json(raw) for raw in conn.execute(text("""
                SELECT a.snapshot_json FROM campaign_candidates c
                JOIN opportunity_assessments a ON a.id=c.assessment_id AND a.company_id=c.company_id
                WHERE c.campaign_run_id=:id
                ORDER BY CASE a.outcome WHEN 'qualified' THEN 0 WHEN 'inconclusive' THEN 1 ELSE 2 END,
                    a.lower_bp DESC,a.confidence_order,a.evidence_recency DESC,a.opportunity_id
            """), {'id': run_id}).scalars()]
            ledger = self.coordinator.source._reservations(conn, run_id)
            sequence = conn.execute(text("""
                SELECT coalesce(max(sequence),0) FROM campaign_events WHERE campaign_run_id=:id
            """), {'id': run_id}).scalar_one()
            return CampaignDetail(run=run, candidates=candidates, ranked=ranked, reservations=ledger,
                remaining=remaining(run.config.campaign_limit, ledger), last_sequence=sequence,
                terminal=run.status in TERMINAL)

    def cancel(self, run_id: str) -> CampaignRunRead:
        return self.coordinator.cancel(run_id)

    def events(self, run_id: str, after=0, limit=200) -> EventBatch:
        if not 0 <= after <= 1000000 or not 1 <= limit <= 500:
            raise ValueError('Invalid event bounds.')
        import json
        with self.store.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            run = self._active(conn, run_id)
            rows = conn.execute(text("""
                SELECT sequence,event_type,created_at,payload_json FROM campaign_events
                WHERE campaign_run_id=:id AND sequence>:after ORDER BY sequence LIMIT :limit
            """), dict(id=run_id, after=after, limit=limit)).mappings().all()
            items = [CampaignEvent(sequence=r['sequence'], event_type=r['event_type'],
                       created_at=r['created_at'], payload=json.loads(r['payload_json'])) for r in rows]
            last = conn.execute(text("""
                SELECT coalesce(max(sequence),0) FROM campaign_events WHERE campaign_run_id=:id
            """), {'id': run_id}).scalar_one()
            return EventBatch(items=items, last_sequence=last, terminal=run.status in TERMINAL)
