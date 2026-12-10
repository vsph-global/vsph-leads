"""Internal bounded HTTP/browser/contact/adaptive child dispatch and reconciliation.

The parent worker lifecycle is not enabled by this module. Child creation,
reservation and parent link commit atomically; the existing worker executes
the child. No external request or provider call is performed here.
"""
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select, text
from sqlalchemy.engine import Connection, Engine

from ..discovery.service import DiscoveryService
from ..durable_run.contracts import (
    AdaptiveJobResult, AdaptiveRunConfig, BrowserJobResult, BrowserRunConfig, BudgetLimits,
    ContactJobResult, ContactRunConfig, DraftRead, JobResult, RunConfig, RunRead,
    SaveDraftRequest, TERMINAL_RUNS,
)
from ..durable_run.service import DurableRunService
from ..browser_audit.capture import CAMPAIGN_BROWSER_FIXTURES
from ..http_audit.campaign_fixtures import match_fixture
from ..http_audit.service import eligibility
from ..skill_draft.registry import DraftRequest
from .budget import Allowance, Reservation, remaining, reserve
from .discovery_stage import CampaignDiscovery, _row, append_event
from .store import CampaignConflict, CampaignStore, _run
from .fencing import ParentLease, check_lease


Stage = Literal['http', 'browser', 'contact', 'adaptive']


def _id(kind: str, *parts: str) -> str:
    return str(uuid5(NAMESPACE_URL, ':'.join(('vsph', kind, 'v1', *parts))))


class CampaignChildJobs:
    def __init__(self, engine: Engine, discovery: DiscoveryService, durable: DurableRunService):
        if discovery.engine is not engine or durable.engine is not engine:
            raise ValueError('Campaign and durable services must share the same engine.')
        self.store = CampaignStore(engine)
        self.discovery = discovery
        self.durable = durable
        self.runs = durable.store

    @staticmethod
    def _link(conn: Connection, run_id: str, company_id: str, stage: Stage):
        return conn.execute(text("""
            SELECT * FROM campaign_children WHERE campaign_run_id = :run
            AND company_id = :company AND stage = :stage
        """), dict(run=run_id, company=company_id, stage=stage)).mappings().one_or_none()

    def _child(self, conn: Connection, link) -> RunRead:
        child = self.runs._run(conn, link['child_run_id'])
        if child is None or child.company_id != link['company_id']:
            raise CampaignConflict('Persisted child run has invalid ownership.')
        if ((link['stage'] == 'http' and not isinstance(child.config, RunConfig))
                or (link['stage'] == 'contact' and not isinstance(child.config, ContactRunConfig))
                or (link['stage'] == 'adaptive' and not isinstance(child.config, AdaptiveRunConfig))
                or (link['stage'] == 'browser' and not isinstance(child.config, BrowserRunConfig))):
            raise CampaignConflict('Persisted child run has invalid stage.')
        return child

    def dispatch(self, run_id: str, company_id: str, stage: Stage, *, lease: ParentLease | None = None) -> RunRead:
        if stage not in ('http', 'browser', 'contact', 'adaptive'):
            raise CampaignConflict('Child stage is not yet supported.')
        # Draft validation may write an unexecuted reusable draft, but no child
        # or resource allocation is created until the serialized transaction.
        with self.store.engine.connect() as conn:
            # SQLite legacy transaction control does not begin a read
            # transaction for SELECT alone. Use one consistent snapshot for
            # the link lookup and parent checks; recheck under BEGIN IMMEDIATE
            # before enqueueing, so a concurrent winner is returned intact.
            conn.exec_driver_sql('BEGIN')
            check_lease(conn, run_id, lease)
            link = self._link(conn, run_id, company_id, stage)
            if link is not None:
                return self._child(conn, link)
            parent = _run(_row(conn, run_id))
            self._check_parent(conn, parent, company_id, stage, datetime.now(timezone.utc))
            prior_audit_id = self._http_audit_id(conn, run_id, company_id) if stage in ('adaptive', 'browser') else None
        company = self.discovery.get(company_id)
        fixture = None if company is None else match_fixture(company)
        if fixture is None or eligibility(company).status != 'supported_fixture':
            raise CampaignConflict('Candidate has no approved campaign recording.')
        config = parent.config
        stage_id = f'{company_id}:{stage}'
        browser_config = None
        if stage == 'browser':
            browser_fixture = CAMPAIGN_BROWSER_FIXTURES.get(fixture.target)
            if browser_fixture is None:
                raise CampaignConflict('No browser recording for the candidate.')
            parent_audit = self.durable.audit.get_audit(company_id, prior_audit_id)
            homepage = next((o for o in parent_audit.observations
                             if o.check_id == 'A-01' and o.status == 'pass'
                             and o.source_url == fixture.target), None)
            if homepage is None:
                raise CampaignConflict('Browser stage requires passing scoped HTTP homepage evidence.')
            allocation = Allowance(browser_tasks=1, tool_calls=1)
            browser_config = BrowserRunConfig(
                company_id=company_id, business_name=company.business_name,
                website_target=fixture.target, fixture=browser_fixture,
                http_audit_id=prior_audit_id, http_evidence_id=homepage.evidence_id,
                effective={'company_id': company_id, 'http_audit_id': prior_audit_id,
                           'http_evidence_id': homepage.evidence_id},
                limits=BudgetLimits(http_requests=0, tool_calls=1, model_decisions=0))
            draft_id = _id('campaign-browser-draft', run_id, company_id)
            draft = DraftRead(id=draft_id, company_id=company_id,
                              created_at=datetime.now(timezone.utc), config=browser_config)
        elif stage == 'adaptive':
            allocation = Allowance(model_decisions=config.model_decisions, tool_calls=config.evidence_lookups)
            skill = DraftRequest(schema_version=1, skill_id='deep_investigation', skill_version=1,
                inputs={'company_id': company_id, 'audit_id': prior_audit_id, 'provider': config.provider,
                        'model_limit': config.model_decisions, 'tool_limit': config.evidence_lookups})
            request = SaveDraftRequest(draft=skill)
        else:
            allocation = (Allowance(http_requests=config.http_requests, tool_calls=1)
                          if stage == 'http' else
                          Allowance(http_requests=config.contact_pages, contact_requests=config.contact_pages, tool_calls=1))
            skill = DraftRequest(schema_version=1, skill_id='website_audit' if stage == 'http' else 'contact_research',
                                 skill_version=1, inputs={'company_id': company_id})
            request = (SaveDraftRequest(draft=skill, fixture=fixture.http_fixture,
                                        request_limit=config.http_requests)
                       if stage == 'http' else
                       SaveDraftRequest(draft=skill, scenario=fixture.contact_scenario,
                                        page_limit=config.contact_pages))
        if stage != 'browser':
            draft = self.durable.save_draft(request, campaign_owned_audit=stage == 'adaptive')
        child_id = _id('campaign-child', run_id, company_id, stage)
        job_id = _id('job', child_id)
        with self.store._write() as conn:
            check_lease(conn, run_id, lease)
            link = self._link(conn, run_id, company_id, stage)
            if link is not None:
                return self._child(conn, link)
            current = _run(_row(conn, run_id))
            now = datetime.now(timezone.utc)
            self._check_parent(conn, current, company_id, stage, now)
            if current.config != config:
                raise CampaignConflict('Campaign configuration changed.')
            company_row = conn.execute(select(self.discovery.companies).where(
                self.discovery.companies.c.id == company_id)).one_or_none()
            latest = None if company_row is None else self.discovery._read(conn, company_row)
            if latest is None or match_fixture(latest) != fixture or eligibility(latest).target != draft.config.website_target:
                raise CampaignConflict('Candidate fixture association changed.')
            if (draft.company_id != company_id or draft.config.company_id != company_id
                    or draft.config.limits.http_requests != allocation.http_requests
                    or draft.config.limits.tool_calls != allocation.tool_calls
                    or draft.config.limits.model_decisions != allocation.model_decisions):
                raise CampaignConflict('Child draft does not match the reserved scope.')
            if stage == 'http' and (not isinstance(draft.config, RunConfig)
                                    or draft.config.fixture != fixture.http_fixture):
                raise CampaignConflict('HTTP child draft mismatch.')
            if stage == 'contact' and (not isinstance(draft.config, ContactRunConfig)
                                       or draft.config.scenario != fixture.contact_scenario
                                       or draft.config.page_limit != allocation.contact_requests):
                raise CampaignConflict('Contact child draft mismatch.')
            if stage == 'adaptive' and (not isinstance(draft.config, AdaptiveRunConfig)
                    or draft.config.audit_id != self._http_audit_id(conn, run_id, company_id)
                    or draft.config.provider != config.provider or draft.config.model_id != config.model_id
                    or draft.config.evidence != 'mocked'):
                raise CampaignConflict('Adaptive child draft mismatch.')
            if stage == 'browser' and (
                    not isinstance(draft.config, BrowserRunConfig)
                    or draft.config.http_audit_id != self._http_audit_id(conn, run_id, company_id)
                    or draft.config.fixture != CAMPAIGN_BROWSER_FIXTURES.get(fixture.target)):
                raise CampaignConflict('Browser child draft mismatch.')
            ledger = CampaignDiscovery._reservations(conn, run_id)
            pending = Reservation(stage_id=stage_id, candidate_id=company_id, allocation=allocation)
            if any(r.stage_id == stage_id for r in ledger):
                raise CampaignConflict('Reservation exists without an owned child link.')
            updated = reserve(config.campaign_limit, config.candidate_limit, ledger, pending)
            conn.execute(text("""
                INSERT INTO campaign_reservations (campaign_run_id, stage_id, reservation_json)
                VALUES (:run, :stage, :reservation)
            """), dict(run=run_id, stage=stage_id, reservation=pending.model_dump_json()))
            if browser_config is not None:
                # Internal draft, reservation, job and ownership are atomic.
                conn.execute(self.runs.drafts.insert().values(
                    id=draft.id, company_id=company_id, skill_id=browser_config.skill_id,
                    skill_version=1, schema_version=1,
                    config_json=browser_config.model_dump_json(), created_at=now.isoformat()))
            created = self.runs.create_run_in_transaction(
                conn, child_id, draft.id, company_id, draft.config.model_dump_json(), job_id, now)
            if not created:
                raise CampaignConflict('Unowned child ID already exists.')
            conn.execute(text("""
                INSERT INTO campaign_children (campaign_run_id, company_id, stage, stage_id, child_run_id, created_at)
                VALUES (:run, :company, :stage, :stage_id, :child, :now)
            """), dict(run=run_id, company=company_id, stage=stage, stage_id=stage_id,
                       child=child_id, now=now.isoformat()))
            conn.execute(text("""
                UPDATE campaign_candidates SET status = 'running',
                    started_at = coalesce(started_at, :now), updated_at = :now
                WHERE campaign_run_id = :run AND company_id = :company
            """), dict(run=run_id, company=company_id, now=now.isoformat()))
            append_event(conn, run_id, 'CHILD_QUEUED', dict(company_id=company_id, stage=stage,
                         child_run_id=child_id, job_id=job_id), now.isoformat())
            append_event(conn, run_id, 'BUDGET_UPDATED', {
                'remaining': remaining(config.campaign_limit, updated).model_dump()}, now.isoformat())
            return self._child(conn, self._link(conn, run_id, company_id, stage))

    def _check_parent(self, conn, parent, company_id: str, stage: Stage, now: datetime) -> None:
        if parent.status != 'running' or parent.source_run_id is None:
            raise CampaignConflict('Campaign discovery is not active or has not completed.')
        if now >= parent.deadline_at:
            raise CampaignConflict('Campaign deadline exceeded.')
        candidate = conn.execute(text("""
            SELECT * FROM campaign_candidates WHERE campaign_run_id = :run
            AND status IN ('pending','running') ORDER BY position LIMIT 1
        """), {'run': parent.id}).mappings().one_or_none()
        if candidate is None or candidate['company_id'] != company_id:
            raise CampaignConflict('Only the next pending candidate may dispatch work.')
        if candidate['started_at'] is not None and now >= (
                datetime.fromisoformat(candidate['started_at']) + timedelta(seconds=parent.config.candidate_seconds)):
            raise CampaignConflict('Candidate deadline exceeded.')
        active = conn.execute(text("""
            SELECT 1 FROM campaign_children WHERE campaign_run_id = :run AND reconciled_at IS NULL
        """), {'run': parent.id}).scalar_one_or_none()
        if active is not None:
            raise CampaignConflict('Campaign already has an unreconciled child.')
        if stage in ('browser', 'adaptive', 'contact'):
            if stage not in parent.config.stages:
                raise CampaignConflict('Requested stage is disabled.')
            if stage != 'browser' and parent.config.browser:
                prior = self._link(conn, parent.id, company_id, 'browser')
                if prior is None or prior['reconciled_at'] is None:
                    raise CampaignConflict('Browser stage must be reconciled first.')
                browser = self._child(conn, prior)
                if (browser.status not in ('completed','partial')
                        or not isinstance(browser.job.result, BrowserJobResult)):
                    raise CampaignConflict('Browser predecessor did not produce usable evidence.')
            self._http_audit_id(conn, parent.id, company_id)
            if stage == 'adaptive' and parent.config.provider not in ('openai', 'ollama'):
                raise CampaignConflict('Adaptive stage requires an explicit mock provider.')
            if stage == 'contact' and 'adaptive' in parent.config.stages:
                prior = self._link(conn, parent.id, company_id, 'adaptive')
                if prior is None or prior['reconciled_at'] is None:
                    raise CampaignConflict('Adaptive stage must be reconciled first.')

    def _http_audit_id(self, conn, run_id, company_id):
        prior = self._link(conn, run_id, company_id, 'http')
        if prior is None or prior['reconciled_at'] is None:
            raise CampaignConflict('HTTP stage must be reconciled first.')
        child = self._child(conn, prior)
        if (child.status not in ('completed','partial') or not isinstance(child.job.result, JobResult)
                or child.job.result.audit_status not in ('completed','partial')):
            raise CampaignConflict('Research stage requires usable HTTP evidence.')
        return child.job.result.audit_id

    def reconcile(self, run_id: str, company_id: str, stage: Stage, *, lease: ParentLease | None = None) -> RunRead:
        """Reconcile terminal child usage once, retaining unknown capacity conservatively."""
        with self.store._write() as conn:
            parent = _run(_row(conn, run_id))
            link = self._link(conn, run_id, company_id, stage)
            if link is None:
                raise LookupError('Owned campaign child not found.')
            child = self._child(conn, link)
            if link['reconciled_at'] is not None or child.status not in TERMINAL_RUNS:
                return child
            if parent.status not in ('running', 'cancelling'):
                raise CampaignConflict('Cannot reconcile child in terminal or inactive campaign.')
            check_lease(conn, run_id, lease)
            ledger = CampaignDiscovery._reservations(conn, run_id)
            pending = next((r for r in ledger if r.stage_id == link['stage_id']), None)
            if pending is None or pending.candidate_id != company_id or pending.attempted is not None:
                raise CampaignConflict('Child reservation is missing or inconsistent.')
            result = child.job.result
            known = isinstance(result, JobResult if stage == 'http' else ContactJobResult)
            if stage == 'browser' and isinstance(result, BrowserJobResult):
                if (not isinstance(child.config, BrowserRunConfig)
                        or result.http_audit_id != child.config.http_audit_id
                        or child.budget.http_requests != 0 or child.budget.model_decisions != 0
                        or child.budget.tool_calls != 1):
                    raise CampaignConflict('Browser result and recorded budget disagree.')
                usage = Allowance(browser_tasks=1, tool_calls=1)
                settled = pending.settle(attempted=usage, confirmed=usage, ambiguous=Allowance())
            elif stage == 'adaptive' and isinstance(result, AdaptiveJobResult):
                model, tool = result.model_usage, result.tool_usage
                if (not isinstance(child.config, AdaptiveRunConfig)
                        or (result.audit_id, result.provider, result.model_id) != (
                            child.config.audit_id, child.config.provider, child.config.model_id)
                        or child.budget.http_requests != 0 or result.requests_used != 0
                        or child.budget.model_decisions != model.attempted
                        or child.budget.tool_calls != tool.attempted
                        or model.attempted != model.confirmed + model.ambiguous
                        or tool.attempted != tool.confirmed + tool.ambiguous):
                    raise CampaignConflict('Adaptive result and recorded budget disagree.')
                settled = pending.settle(
                    attempted=Allowance(model_decisions=model.attempted, tool_calls=tool.attempted),
                    confirmed=Allowance(model_decisions=model.confirmed, tool_calls=tool.confirmed),
                    ambiguous=Allowance(model_decisions=model.ambiguous, tool_calls=tool.ambiguous))
            elif known:
                if child.budget.http_requests != result.requests_used or child.budget.model_decisions != 0:
                    raise CampaignConflict('Child result and recorded budget disagree.')
                usage = Allowance(http_requests=result.requests_used, tool_calls=child.budget.tool_calls,
                                  contact_requests=result.requests_used if stage == 'contact' else 0)
                settled = pending.settle(attempted=usage, confirmed=usage, ambiguous=Allowance())
            elif child.status == 'cancelled' and child.job.attempt == 0 and child.job.checkpoint is None:
                settled = pending.settle(attempted=Allowance(), confirmed=Allowance(), ambiguous=Allowance())
            else:
                # No trustworthy terminal result: charge the full allocation.
                settled = pending.settle(attempted=pending.allocation, confirmed=Allowance(),
                                         ambiguous=pending.allocation)
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(text("""
                UPDATE campaign_reservations SET reservation_json = :reservation
                WHERE campaign_run_id = :run AND stage_id = :stage
            """), dict(run=run_id, stage=link['stage_id'], reservation=settled.model_dump_json()))
            conn.execute(text("""
                UPDATE campaign_children SET reconciled_at = :now WHERE child_run_id = :child
            """), dict(now=now, child=child.id))
            append_event(conn, run_id, 'CHILD_RECONCILED', {
                'company_id': company_id, 'stage': stage, 'child_run_id': child.id,
                'status': child.status, 'ambiguous': settled.ambiguous.model_dump()}, now)
            updated = tuple(settled if r.stage_id == settled.stage_id else r for r in ledger)
            append_event(conn, run_id, 'BUDGET_UPDATED', {
                'remaining': remaining(parent.config.campaign_limit, updated).model_dump()}, now)
            return child
