"""Optional contextual assistant: scoped explanation, comparison, draft research
through the same preflight; conventional fallback. Read-only; no provider,
no writes, no new provider unless separately configured."""

from ..assistant.contracts import (AssistantStatus, Citation, DraftSkillInput,
                                   Intent, TurnRequest, TurnResponse)
from ..discovery.service import DiscoveryService
from ..durable_run.service import DurableRunService
from ..http_audit.service import AuditService
from ..provider_settings.service import SettingsService
from ..qualification.service import QualificationService
from ..review_collections.service import ReviewService

MAX_FACTS = 8
MAX_CITATIONS = 6


def _company_label(company) -> str:
    return company.business_name or company.website_url or 'Unknown business'


def _facts_from_company(company) -> tuple[list[str], list[Citation]]:
    facts = []
    if company.business_name:
        facts.append(f"Business name: {company.business_name}.")
    if company.website_url:
        facts.append(f"Website hint: {company.website_url}.")
    facts.append(f"Identity status: {company.identity_status}.")
    facts.append(f"Website status: {company.website_status}.")
    citations = [Citation(kind='company', id=company.id, label=_company_label(company))]
    if company.source_details:
        facts.append(f"Identity resolution: {company.source_details.identity_resolution}.")
        facts.append(f"Website resolution: {company.source_details.website_resolution}.")
        for obs in company.source_details.observations[:3]:
            facts.append(f"Recorded observation from {obs.source_id}: {obs.resolution_note}.")
    return facts, citations


class AssistantService:
    def __init__(self, discovery: DiscoveryService, audit: AuditService,
                 qualification: QualificationService, durable: DurableRunService,
                 contacts, settings: SettingsService, reviews: ReviewService):
        self.discovery = discovery
        self.audit = audit
        self.qualification = qualification
        self.durable = durable
        self.contacts = contacts
        self.settings = settings
        self.reviews = reviews

    def _resolve(self, request: TurnRequest):
        company = None
        if request.company_id:
            company = self.discovery.get(request.company_id)
            if company is None or company.id != request.company_id:
                return None, None, 'company_not_found'
        return company, request, None

    def turn(self, request: TurnRequest) -> TurnResponse:
        turn_id = str(__import__('uuid').uuid4())
        company, _, error = self._resolve(request)
        if error == 'company_not_found':
            return TurnResponse(turn_id=turn_id, status='unsupported',
                                facts=[], inference=[], unknowns=['Company not found.'],
                                citations=[], draft=None, generated=False)
        if request.intent == 'lookup' or request.intent == 'explain':
            return self._lookup_explain(turn_id, company, request)
        if request.intent == 'compare':
            return self._compare(turn_id, company, request)
        if request.intent == 'draft':
            return self._draft(turn_id, company, request)
        return TurnResponse(turn_id=turn_id, status='unsupported',
                            facts=[], inference=[], unknowns=['Unsupported intent.'],
                            citations=[], draft=None, generated=False)

    def _lookup_explain(self, turn_id: str, company, request: TurnRequest) -> TurnResponse:
        if company is None:
            return TurnResponse(turn_id=turn_id, status='ambiguous',
                                facts=[], inference=[],
                                unknowns=['No company selected. Specify a company.'],
                                citations=[], draft=None, generated=False)
        facts, citations = _facts_from_company(company)
        inference = []
        unknowns = []
        if company.source_details and company.source_details.identity_resolution == 'unresolved':
            unknowns.append('Identity is unresolved; no verified business claim.')
        if not company.website_url:
            unknowns.append('No website hint is stored; audit eligibility is not established.')
        history = self.audit.history(company.id, limit=1)
        assessments = self.qualification.page(company_id=company.id, limit=1)
        facts = facts[:4]
        if company.source_details:
            facts.append(f"Recorded source observations: {len(company.source_details.observations)}.")
        facts.append(f'Recorded website audit count: {history.total}.')
        if history.total:
            citations.append(Citation(kind='audit', id=history.items[0].id, label='Latest recorded audit'))
        else:
            unknowns.append('No website audit is stored.')
        if assessments.items:
            assessment = assessments.items[0]
            facts.append(f"Latest stored assessment outcome: {getattr(assessment.outcome, 'value', assessment.outcome)}.")
            citations.append(Citation(kind='opportunity', id=assessment.id, label='Latest stored assessment'))
        else:
            unknowns.append('No qualification assessment is stored.')
        return TurnResponse(turn_id=turn_id, status='ok',
                            facts=facts[:MAX_FACTS], inference=inference,
                            unknowns=unknowns, citations=citations[:MAX_CITATIONS],
                            draft=None, generated=False)

    def _compare(self, turn_id: str, company, request: TurnRequest) -> TurnResponse:
        ids = list(dict.fromkeys(cid for cid in request.company_ids if cid)) or ([company.id] if company else [])
        if not 2 <= len(ids) <= 4:
            return TurnResponse(turn_id=turn_id, status='ambiguous',
                                facts=[], inference=[],
                                unknowns=['Choose two to four distinct stored businesses to compare.'],
                                citations=[], draft=None, generated=False)
        facts, citations = [], []
        for cid in ids:
            c = self.discovery.get(cid)
            if c is None:
                unknowns = [f'Company {cid} not found.']
                return TurnResponse(turn_id=turn_id, status='unsupported',
                                    facts=[], inference=[], unknowns=unknowns,
                                    citations=[], draft=None, generated=False)
            f, cit = _facts_from_company(c)
            facts.extend(f[:2])
            citations.extend(cit[:1])
        inference = ['Compared stored identity and website hints; neither implies purchase intent.']
        return TurnResponse(turn_id=turn_id, status='ok',
                            facts=facts[:MAX_FACTS], inference=inference,
                            unknowns=[], citations=citations[:MAX_CITATIONS],
                            draft=None, generated=False)

    def _draft(self, turn_id: str, company, request: TurnRequest) -> TurnResponse:
        if company is None:
            return TurnResponse(turn_id=turn_id, status='ambiguous',
                                facts=[], inference=[],
                                unknowns=['No company selected for draft research.'],
                                citations=[], draft=None, generated=False)
        # Choose a registered local template, not a provider-backed answer.
        message = request.message.casefold()
        skill = 'contact_research' if any(term in message for term in ('contact', 'phone', 'email')) else 'website_audit'
        facts, citations = _facts_from_company(company)
        return TurnResponse(turn_id=turn_id, status='ok',
                            facts=facts[:2], inference=['Prepared a local research template from your selected business.'],
                            unknowns=['The plan does not verify the business or authorize a live request.'],
                            citations=citations,
                            draft=DraftSkillInput(skill_id=skill, inputs={'company_id': company.id},
                                                  note='Open the proposed skill and review its configuration before running anything.'),
                            generated=False)
