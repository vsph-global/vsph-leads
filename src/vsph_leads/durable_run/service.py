"""Durable run application service: frozen drafts, idempotent start, monitor reads."""
import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.engine import Engine

from ..discovery.service import DiscoveryService
from ..adaptive_research.evidence import scope_for_audit
from ..adaptive_research.preflight import eligible as mock_eligible, mock_preflight
from ..provider_settings.adapters import ProviderFailure
from ..http_audit.service import AuditService, eligibility
from ..http_audit.campaign_fixtures import match_fixture
from ..skill_draft.registry import DraftRequest, preview
from .contracts import (AdaptiveRunConfig, BrowserRunConfig, BudgetLimits, ContactRunConfig, DraftRead, EventBatch, RunConfig,
                        RunRead, SaveDraftRequest, StartRunRequest)
from .store import RunStore


class DraftInvalid(ValueError):
    pass


class RunConflict(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _valid_id(value: str) -> bool:
    return (isinstance(value, str) and 1 <= len(value) <= 80
            and all(c.isascii() and (c.isalnum() or c in '_-') for c in value))


class DurableRunService:
    def __init__(self, engine: Engine, discovery: DiscoveryService, audit: AuditService):
        self.engine, self.discovery, self.audit = engine, discovery, audit
        self.store = RunStore(engine)

    def save_draft(self, body: SaveDraftRequest, *, campaign_owned_audit: bool = False) -> DraftRead:
        if (body.draft.skill_id not in ('website_audit', 'contact_research', 'deep_investigation')
                or body.draft.skill_version != 1):
            raise DraftInvalid('Only supported synthetic research skills, version 1, may execute.')
        plan = preview(body.draft, self.discovery.get)
        if not plan.valid:
            raise DraftInvalid('; '.join(plan.errors.values()) or 'The draft is not valid.')
        if plan.effective is None or plan.stored_target is None:
            raise DraftInvalid('A stored company target is required.')
        company_id = plan.stored_target.company_id
        company = self.discovery.get(company_id)
        if company is None:
            raise DraftInvalid('The stored company was not found.')
        target = eligibility(company)
        if target.status != 'supported_fixture' or target.target is None:
            raise DraftInvalid('The stored target is not eligible for synthetic research: '
                               + target.reason)
        association = match_fixture(company)
        if association is not None:
            if body.draft.skill_id == 'website_audit' and body.fixture != association.http_fixture:
                raise DraftInvalid('Selected HTTP recording is not available for this target.')
            if body.draft.skill_id == 'contact_research' and body.scenario != association.contact_scenario:
                raise DraftInvalid('Selected contact recording is not available for this target.')
        if body.draft.skill_id == 'website_audit':
            config = RunConfig(
                company_id=company.id, business_name=company.business_name,
                website_target=target.target, fixture=body.fixture,
                request_limit=body.request_limit, skill_id=body.draft.skill_id,
                skill_version=body.draft.skill_version, effective=plan.effective,
                limits=BudgetLimits(model_decisions=0, tool_calls=1,
                                    http_requests=body.request_limit))
            canonical = json.dumps({'draft': body.draft.model_dump(), 'fixture': body.fixture,
                                    'request_limit': body.request_limit},
                                   sort_keys=True, separators=(',', ':'))
        elif body.draft.skill_id == 'deep_investigation':
            effective = plan.effective
            provider = effective['provider']
            audit_id = effective['audit_id']
            try:
                scope = scope_for_audit(self.audit, company.id, audit_id, exact=campaign_owned_audit)
                preflight = mock_preflight(provider)
            except (LookupError, ValueError, ProviderFailure):
                raise DraftInvalid('Select an eligible stored synthetic audit.') from None
            config = AdaptiveRunConfig(
                company_id=company.id, business_name=company.business_name, website_target=target.target,
                provider=provider, model_id=f'fixture-{provider}-v1', audit_id=audit_id, scope=scope, preflight=preflight,
                effective=effective, limits=BudgetLimits(model_decisions=effective['model_limit'],
                    tool_calls=effective['tool_limit'], http_requests=0))
            canonical = json.dumps(config.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))
        else:
            effective = {**plan.effective, 'request_limit': body.page_limit}
            config = ContactRunConfig(
                company_id=company.id, business_name=company.business_name,
                website_target=target.target, scenario=body.scenario,
                page_limit=body.page_limit, skill_id=body.draft.skill_id,
                skill_version=body.draft.skill_version, effective=effective,
                limits=BudgetLimits(model_decisions=0, tool_calls=1,
                                    http_requests=body.page_limit))
            canonical = json.dumps({'draft': body.draft.model_dump(),
                                    'scenario': body.scenario,
                                    'page_limit': body.page_limit},
                                   sort_keys=True, separators=(',', ':'))
        draft_id = str(uuid5(NAMESPACE_URL, 'vsph:run-draft:v1:' + canonical))
        existing = self.store.get_draft(draft_id)
        if existing is not None:
            return existing
        created = _now()
        self.store.insert_draft(draft_id, company.id, config.skill_id, config.skill_version,
                                body.draft.schema_version, config.model_dump_json(), created)
        saved = self.store.get_draft(draft_id)
        if saved is None:
            raise DraftInvalid('The draft could not be saved.')
        return saved

    def get_draft(self, draft_id: str) -> DraftRead:
        if not _valid_id(draft_id):
            raise LookupError('Draft not found')
        draft = self.store.get_draft(draft_id)
        if draft is None:
            raise LookupError('Draft not found')
        return draft

    def list_drafts(self, company_id: str, limit: int = 20, offset: int = 0) -> tuple[list[DraftRead], int]:
        if not _valid_id(company_id) or self.discovery.get(company_id) is None:
            raise LookupError('Company not found')
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid page bounds')
        return self.store.list_drafts(company_id, limit, offset)

    def start(self, draft_id: str, body: StartRunRequest) -> RunRead:
        draft = self.get_draft(draft_id)
        if not body.confirmed:
            raise RunConflict('Explicit run confirmation is required.')
        if isinstance(draft.config, BrowserRunConfig):
            raise RunConflict('Browser campaign jobs must be dispatched by the owning campaign.')
        run_id = str(uuid5(NAMESPACE_URL, f'vsph:run:v1:{draft_id}:{body.request_id}'))
        existing = self.store.get_run(run_id)
        if existing is not None:
            return existing
        plan = preview(DraftRequest(schema_version=draft.config.schema_version,
                                    skill_id=draft.config.skill_id,
                                    skill_version=draft.config.skill_version,
                                    inputs=draft.config.effective), self.discovery.get)
        if not plan.valid:
            raise RunConflict('The saved draft is no longer valid.')
        company = self.discovery.get(draft.company_id)
        target = None if company is None else eligibility(company)
        if (target is None or target.status != 'supported_fixture'
                or target.target != draft.config.website_target):
            raise RunConflict('The saved target is no longer eligible: '
                              + (target.reason if target is not None else 'company not found'))
        if isinstance(draft.config, AdaptiveRunConfig):
            if not mock_eligible(draft.config.preflight, draft.config.provider, draft.config.model_id):
                raise RunConflict('Frozen mock preflight is not eligible.')
            try:
                current_scope = scope_for_audit(self.audit, draft.company_id, draft.config.audit_id)
            except (ValueError, LookupError):
                raise RunConflict('Stored audit scope is no longer available.') from None
            if current_scope != draft.config.scope:
                raise RunConflict('Stored audit scope changed.')
        job_id = str(uuid5(NAMESPACE_URL, f'vsph:job:v1:{run_id}'))
        self.store.create_run(run_id, draft_id, draft.company_id,
                              draft.config.model_dump_json(), job_id, _now())
        run = self.store.get_run(run_id)
        if run is None:
            raise RunConflict('The run could not be created.')
        return run

    def get_run(self, run_id: str) -> RunRead:
        if not _valid_id(run_id):
            raise LookupError('Run not found')
        run = self.store.get_run(run_id)
        if run is None:
            raise LookupError('Run not found')
        return run

    def list_runs(self, company_id: str, limit: int = 20, offset: int = 0) -> tuple[list[RunRead], int]:
        if not _valid_id(company_id) or self.discovery.get(company_id) is None:
            raise LookupError('Company not found')
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid page bounds')
        return self.store.list_runs(company_id, limit, offset)

    def cancel(self, run_id: str) -> RunRead:
        if not _valid_id(run_id):
            raise LookupError('Run not found')
        run = self.store.request_cancel(run_id)
        if run is None:
            raise LookupError('Run not found')
        return run

    def events(self, run_id: str, after: int = 0) -> EventBatch:
        if not _valid_id(run_id) or after < 0:
            raise LookupError('Run not found')
        batch = self.store.events_since(run_id, after)
        if batch is None:
            raise LookupError('Run not found')
        return batch
