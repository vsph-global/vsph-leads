"""Trusted, preview-only research skill contract. No acquisition or dispatch."""
from collections.abc import Callable
from typing import Annotated, Literal, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from ..discovery.source import POLICY_VERSION, SOURCE_ID, SourceRequest

if TYPE_CHECKING:
    from ..discovery.contracts import CompanyRead

Key = Annotated[str, StringConstraints(min_length=1, max_length=80)]
Value = Annotated[str, StringConstraints(max_length=200)] | int | None


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: int
    skill_id: Key
    skill_version: int
    inputs: dict[Key, Value] = Field(max_length=12)


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class InputField(Frozen):
    key: str
    label: str
    kind: Literal['text', 'company', 'integer', 'choice']
    required: bool = False
    default: Value = None
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] = ()


class Capability(Frozen):
    id: str
    available: bool
    reason: str


class Skill(Frozen):
    skill_id: str
    version: Literal[1] = 1
    label: str
    description: str
    workflow_id: str
    result_view: str
    fields: tuple[InputField, ...]
    capabilities: tuple[Capability, ...]
    source_requirements: tuple[str, ...]
    model_requirements: tuple[str, ...] = ()
    policy_refs: tuple[str, ...] = ('docs/12_SECURITY.md', 'docs/M0_FEASIBILITY.md')
    evidence_requirements: tuple[str, ...]
    availability: Literal['preview_only'] = 'preview_only'
    reason: str = 'Preview only; execution requires an eligible synthetic fixture and an explicit confirmed run.'


REPLAY = Capability(id='recorded_source', available=True, reason='Synthetic recording only; not live coverage.')
STORED = Capability(id='stored_company', available=True, reason='Read-only stored identity and provenance.')
LIVE = Capability(id='approved_live_source', available=False, reason='No live source approved under restricted M0.')
PROVIDER = Capability(id='model_provider', available=False, reason='Provider configuration is not available in this slice; no provider is authorized.')
AUDIT_FIXTURE = Capability(id='synthetic_http_audit', available=True, reason='TCT-007 provides a separate, explicitly confirmed synthetic audit for an eligible fixture; this draft does not grant target eligibility.')
AUDIT = Capability(id='audit_execution', available=False, reason='Audit execution through a research draft is unavailable; no live website screening is authorized.')
CONTACT_FIXTURE = Capability(id='synthetic_contact_research', available=True, reason='TCT-014 replays a bounded synthetic contact fixture only on explicit confirmation; no live fetch or outreach.')
RUN = Capability(id='durable_run', available=True, reason='Durable single-job execution is available for explicitly confirmed synthetic fixtures (TCT-011/TCT-014).')


def text(key: str, label: str, required: bool = False) -> InputField:
    return InputField(key=key, label=label, kind='text', required=required)


def choice(key: str, label: str, choices: tuple[str, ...], default: str) -> InputField:
    return InputField(key=key, label=label, kind='choice', choices=choices, default=default)


def limit(key: str, label: str, default: int, minimum: int, maximum: int) -> InputField:
    return InputField(key=key, label=label, kind='integer', default=default, minimum=minimum, maximum=maximum)


def recorded_limit(key: str, label: str) -> InputField:
    schema = SourceRequest.model_json_schema()['properties'][key]
    return limit(key, label, schema['default'], schema['minimum'], schema['maximum'])


TARGET = (text('query', 'Research query', True), text('city', 'City / geography'), text('industry', 'Industry'))
COMPANY = InputField(key='company_id', label='Stored company ID', kind='company', required=True)
SOURCE = choice('source_id', 'Source (synthetic fixture)', (SOURCE_ID,), SOURCE_ID)
CAPS = (recorded_limit('candidate_limit', 'Candidate limit'), recorded_limit('request_limit', 'Recorded request limit'))
PROPOSED_LIMIT = limit('request_limit', 'Proposed request cap (not authorized)', 1, 0, 1)
CONTACT_LIMIT = limit('request_limit', 'Recorded page limit', 8, 1, 16)
MODEL = choice('provider', 'Intended model provider', ('none', 'ollama', 'openai'), 'none')


def registry() -> tuple[Skill, ...]:
    return (
        Skill(skill_id='business_discovery', label='Business discovery', description='Configure a bounded synthetic source replay plan.',
              workflow_id='discover', result_view='candidate_hints', fields=TARGET + (SOURCE,) + CAPS,
              capabilities=(REPLAY, RUN), source_requirements=(SOURCE_ID,),
              policy_refs=('docs/12_SECURITY.md', 'docs/M0_FEASIBILITY.md', POLICY_VERSION),
              evidence_requirements=('Source attribution, observation timestamp and identity uncertainty',)),
        Skill(skill_id='website_audit', label='Website audit', description='Inspect the intended audit target from a stored company.',
              workflow_id='audit', result_view='audit_evidence', fields=(COMPANY, choice('scope', 'Audit scope', ('homepage',), 'homepage'), PROPOSED_LIMIT),
              capabilities=(STORED, AUDIT_FIXTURE, AUDIT, RUN), source_requirements=('stored_company', 'approved_website'),
              evidence_requirements=('Verified website identity, timestamped observations and coverage',)),
        Skill(skill_id='opportunity_finder', label='Opportunity finder', description='Draft a service-focused qualification plan; no scoring is available.',
              workflow_id='qualify', result_view='opportunities', fields=TARGET + (choice('service', 'Service focus', ('website_modernization',), 'website_modernization'), SOURCE, MODEL) + CAPS,
              capabilities=(REPLAY, LIVE, PROVIDER, Capability(id='qualification', available=False, reason='Qualification is not implemented.'), RUN),
              source_requirements=(SOURCE_ID, 'approved_live_source'), model_requirements=('ollama', 'openai'),
              policy_refs=('docs/12_SECURITY.md', 'docs/M0_FEASIBILITY.md', POLICY_VERSION),
              evidence_requirements=('Evidence-linked service fit, uncertainty and qualification rubric',)),
        Skill(skill_id='contact_research', label='Contact research', description='Replay a bounded synthetic contact fixture; no live collection or outreach.',
              workflow_id='contacts', result_view='contact_evidence', fields=(COMPANY, choice('scope', 'Permitted channel scope', ('public_business_channel',), 'public_business_channel'), CONTACT_LIMIT),
              capabilities=(STORED, CONTACT_FIXTURE, LIVE, RUN), source_requirements=('stored_company', 'approved_live_source'),
              evidence_requirements=('Public business channel provenance; no private contact collection',)),
        Skill(skill_id='deep_investigation', label='Deep investigation', description='Investigate one stored synthetic audit with a mocked native model; no live inference.',
              workflow_id='investigate', result_view='evidence', fields=(COMPANY, text('audit_id', 'Stored audit ID', True),
                  choice('provider', 'Mock provider', ('ollama', 'openai'), 'ollama'),
                  limit('model_limit', 'Mock model decisions', 4, 0, 8), limit('tool_limit', 'Evidence lookups', 2, 0, 12)),
              capabilities=(STORED, Capability(id='synthetic_model_replay', available=True, reason='Bounded native mock replay only; live inference remains denied.'), LIVE, RUN),
              source_requirements=('stored_company', 'stored_synthetic_audit'), model_requirements=('ollama', 'openai'), evidence_requirements=('Evidence gap and bounded observations',)),
        Skill(skill_id='compare_leads', label='Compare leads', description='Stored-record comparison is read-only, not a research run; comparison UI is not implemented.',
              workflow_id='compare_stored', result_view='comparison', fields=(),
              capabilities=(STORED, Capability(id='comparison', available=False, reason='Stored comparison feature is not implemented.')),
              source_requirements=('stored_company',), evidence_requirements=('Comparable stored evidence and explicit missing values',),
              reason='Stored comparison is not research execution; full comparison is deferred.'),
    )


class StoredTarget(BaseModel):
    company_id: str
    business_name: str | None
    website_url: str | None
    identity_status: str
    website_status: str


class PlanPreview(BaseModel):
    schema_version: Literal[1] = 1
    requested: DraftRequest
    effective: dict[str, Value] | None = None
    applied_defaults: list[str] = Field(default_factory=list)
    valid: bool = False
    errors: dict[str, str] = Field(default_factory=dict)
    capabilities: tuple[Capability, ...] = ()
    source_requirements: tuple[str, ...] = ()
    model_requirements: tuple[str, ...] = ()
    provider_selection: Literal['none', 'ollama', 'openai'] | None = None
    policy_refs: tuple[str, ...] = ()
    evidence_requirements: tuple[str, ...] = ()
    blockers: list[str] = Field(default_factory=list)
    stored_target: StoredTarget | None = None
    execution_eligible: Literal[False] = False
    authorized_external_requests: Literal[0] = 0
    authorized_model_calls: Literal[0] = 0
    restrictions: tuple[str, ...] = ('Local synthetic scope only.', 'Preview cannot acquire, persist, audit, infer or dispatch.', 'Configured caps are not execution permission.')


def preview(draft: DraftRequest, get_company: Callable[[str], 'CompanyRead | None']) -> PlanPreview:
    plan = PlanPreview(requested=draft)
    skill = next((s for s in registry() if s.skill_id == draft.skill_id), None)
    if draft.schema_version != 1:
        plan.errors['schema_version'] = 'Unsupported draft schema version.'
    if skill is None or skill.version != draft.skill_version:
        plan.errors['skill_id'] = 'Unsupported skill or version.'
        return plan
    plan.capabilities, plan.policy_refs, plan.evidence_requirements = skill.capabilities, skill.policy_refs, skill.evidence_requirements
    plan.source_requirements, plan.model_requirements = skill.source_requirements, skill.model_requirements
    plan.blockers = list(dict.fromkeys([skill.reason] + [c.reason for c in skill.capabilities if not c.available]))
    fields = {f.key: f for f in skill.fields}
    for key in sorted(draft.inputs.keys() - fields.keys()):
        plan.errors[key] = 'Unsupported input for this skill.'
    effective: dict[str, Value] = {}
    for field in skill.fields:
        value = draft.inputs.get(field.key, field.default)
        if field.key not in draft.inputs and field.default is not None:
            plan.applied_defaults.append(field.key)
        if isinstance(value, str):
            value = value.strip()
        if value is None or value == '':
            if field.required or field.default is not None:
                plan.errors[field.key] = 'A value is required.'
            value = None
        elif field.kind == 'integer':
            if type(value) is not int or field.minimum is None or field.maximum is None or not field.minimum <= value <= field.maximum:
                plan.errors[field.key] = f'Enter an integer from {field.minimum} to {field.maximum}.'
        elif not isinstance(value, str):
            plan.errors[field.key] = 'Enter text.'
        elif field.kind == 'choice' and value not in field.choices:
            plan.errors[field.key] = 'Selection is not permitted for this skill.'
        effective[field.key] = value
    if plan.errors:
        return plan
    if 'source_id' in effective:
        try:
            recorded = SourceRequest.model_validate({k: effective[k] for k in ('query', 'city', 'industry', 'source_id', 'candidate_limit', 'request_limit')})
        except ValidationError as exc:
            for error in exc.errors():
                plan.errors[str(error['loc'][0])] = 'Invalid recorded-source input.'
            return plan
        effective.update(query=recorded.query, city=recorded.city, industry=recorded.industry)
        if recorded.request_limit == 0:
            plan.blockers.append('Recorded request cap is zero.')
    if 'company_id' in effective:
        company_id = effective['company_id']
        assert isinstance(company_id, str)
        company = get_company(company_id)
        if company is None or company.id != company_id:
            plan.errors['company_id'] = 'Stored company not found.'
            return plan
        details = company.source_details
        plan.stored_target = StoredTarget(company_id=company.id, business_name=company.business_name,
            website_url=company.website_url, identity_status=details.identity_resolution if details else company.identity_status,
            website_status=details.website_resolution if details else company.website_status)
        if skill.skill_id == 'website_audit':
            plan.blockers.append('Website identity is not verified; stored hints are not audit permission.')
    provider = effective.get('provider', 'none')
    if provider in ('none', 'ollama', 'openai'):
        plan.provider_selection = provider
    plan.valid = True
    plan.effective = effective
    return plan
