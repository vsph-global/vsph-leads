"""Side-effect-free opportunity campaign configuration and effective preview.

Execution is intentionally unavailable until the durable campaign coordinator,
multi-company fixtures and qualification evidence scoping are integrated.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..discovery.source import POLICY_VERSION, SOURCE_ID
from ..qualification.scoring import RUBRIC_VERSION
from ..skill_draft.registry import DraftRequest, preview
from .budget import Allowance


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Provider = Literal['none', 'ollama', 'openai']
Stage = Literal['discovery', 'identity', 'http', 'browser', 'adaptive', 'contact', 'qualification']


class Frozen(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)


class StageOptions(Frozen):
    http_requests: int = Field(default=8, ge=1, le=12)
    browser: bool = False
    adaptive: bool = False
    model_decisions: int = Field(default=4, ge=0, le=8)
    evidence_lookups: int = Field(default=2, ge=0, le=12)
    contact: bool = True
    contact_pages: int = Field(default=8, ge=1, le=16)


class CampaignDraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal[1] = 1
    name: Name
    skill: DraftRequest
    opportunity_target: int = Field(default=3, ge=1, le=20)
    stages: StageOptions = Field(default_factory=StageOptions)
    campaign_limit: Allowance = Field(default_factory=lambda: Allowance(
        source_requests=1, http_requests=160, browser_tasks=10,
        model_decisions=40, tool_calls=120, contact_requests=80))
    candidate_limit: Allowance = Field(default_factory=lambda: Allowance(
        http_requests=16, browser_tasks=1, model_decisions=4,
        tool_calls=6, contact_requests=8))
    campaign_seconds: int = Field(default=3600, ge=1, le=3600)
    candidate_seconds: int = Field(default=300, ge=1, le=300)
    concurrency: Literal[1] = 1


class EffectiveCampaign(Frozen):
    schema_version: Literal[1] = 1
    workflow_version: Literal['synthetic-campaign-v1'] = 'synthetic-campaign-v1'
    name: str
    skill_id: Literal['opportunity_finder'] = 'opportunity_finder'
    skill_version: Literal[1] = 1
    query: str
    city: str | None
    industry: str | None
    service: Literal['website_modernization'] = 'website_modernization'
    source_id: Literal['synthetic_directory_v1'] = SOURCE_ID
    source_policy: Literal['recorded-only-v1'] = POLICY_VERSION
    source_requests: int
    discovered_candidate_limit: int
    opportunity_target: int
    provider: Provider
    model_id: Literal['fixture-openai-v1', 'fixture-ollama-v1'] | None
    stages: tuple[Stage, ...]
    http_requests: int
    browser: bool
    model_decisions: int
    evidence_lookups: int
    contact_pages: int
    campaign_limit: Allowance
    candidate_limit: Allowance
    campaign_seconds: int
    candidate_seconds: int
    concurrency: Literal[1] = 1
    rubric_version: str = RUBRIC_VERSION
    qualification_policy: Literal['synthetic-qualification-v1'] = 'synthetic-qualification-v1'
    mapping_version: Literal['fixture-service-map-v1'] = 'fixture-service-map-v1'
    evidence_requirements: tuple[str, ...]


class CampaignPreview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    requested: CampaignDraftRequest
    effective: EffectiveCampaign | None = None
    valid: bool = False
    errors: dict[str, str] = Field(default_factory=dict)
    blockers: tuple[str, ...] = ()
    execution_eligible: Literal[False] = False
    authorized_external_requests: Literal[0] = 0
    authorized_model_calls: Literal[0] = 0
    restrictions: tuple[str, ...] = (
        'Synthetic recorded source only; no live coverage.',
        'Provider selection refers to native mock replay only.',
        'Preview does not acquire, persist, dispatch or call a provider.',
        'Source query and filters apply to the recorded corpus, not a live directory.',
    )


def preview_campaign(body: CampaignDraftRequest) -> CampaignPreview:
    result = CampaignPreview(requested=body)
    if body.skill.skill_id != 'opportunity_finder':
        result.errors['skill'] = 'Only opportunity finder can configure a campaign in this slice.'
        return result
    plan = preview(body.skill, lambda _: None)
    if not plan.valid or plan.effective is None:
        result.errors.update(plan.errors)
        if not result.errors:
            result.errors['skill'] = 'Invalid skill draft.'
        return result
    effective = plan.effective
    stages = body.stages
    provider = plan.provider_selection
    if provider not in ('none', 'ollama', 'openai'):
        result.errors['provider'] = 'Select an explicit supported provider.'
    elif stages.adaptive and provider == 'none':
        result.errors['provider'] = 'Adaptive research requires an explicitly selected mock provider.'
    elif not stages.adaptive and provider != 'none':
        result.errors['provider'] = 'Select none when adaptive research is disabled.'
    if stages.adaptive and stages.model_decisions == 0:
        result.errors['model_decisions'] = 'Adaptive research requires a positive model allowance.'
    if body.candidate_seconds > body.campaign_seconds:
        result.errors['candidate_seconds'] = 'Candidate deadline cannot exceed campaign deadline.'
    count = effective['candidate_limit']
    source_cap = effective['request_limit']
    if body.opportunity_target > count:
        result.errors['opportunity_target'] = 'Target cannot exceed the discovered candidate limit.'
    if body.candidate_limit.source_requests:
        result.errors['candidate_limit'] = 'Source acquisition is campaign-scoped, not candidate-scoped.'
    hard_cap = Allowance(source_requests=1, http_requests=500, browser_tasks=20,
                         model_decisions=160, tool_calls=280, contact_requests=320)
    per_cap = Allowance(http_requests=28, browser_tasks=1, model_decisions=8,
                        tool_calls=14, contact_requests=16)
    if not body.campaign_limit.fits(hard_cap):
        result.errors['campaign_limit'] = 'Campaign allowance exceeds synthetic policy caps.'
    if not body.candidate_limit.fits(per_cap):
        result.errors['candidate_limit'] = 'Candidate allowance exceeds synthetic policy caps.'
    if source_cap > body.campaign_limit.source_requests:
        result.errors['source_requests'] = 'Recorded source cap exceeds campaign allowance.'
    # Each configured stage is a maximum; HTTP allowance also covers contact pages.
    # Do not assume every candidate will receive every optional stage.
    minimum_screen = Allowance(http_requests=stages.http_requests, tool_calls=1)
    if not minimum_screen.fits(body.campaign_limit) or not minimum_screen.fits(body.candidate_limit):
        result.errors['http_requests'] = 'HTTP screening allocation exceeds candidate or campaign allowance.'
    if result.errors:
        return result
    blockers = [
        'Durable campaign orchestration and multi-company fixture eligibility are not integrated.',
        'Campaign-scoped qualification contact evidence is not integrated.',
    ]
    if source_cap == 0:
        blockers.append('Recorded source request cap is zero.')
    ordered: list[Stage] = ['discovery', 'identity', 'http']
    if stages.browser:
        ordered.append('browser')
    if stages.adaptive:
        ordered.append('adaptive')
    if stages.contact:
        ordered.append('contact')
    ordered.append('qualification')
    result.effective = EffectiveCampaign(
        name=body.name, query=effective['query'], city=effective['city'],
        industry=effective['industry'], source_requests=source_cap,
        discovered_candidate_limit=count, opportunity_target=body.opportunity_target,
        provider=provider, model_id=None if provider == 'none' else f'fixture-{provider}-v1',
        stages=tuple(ordered), http_requests=stages.http_requests, browser=stages.browser,
        model_decisions=stages.model_decisions if stages.adaptive else 0,
        evidence_lookups=stages.evidence_lookups if stages.adaptive else 0,
        contact_pages=stages.contact_pages if stages.contact else 0,
        campaign_limit=body.campaign_limit, candidate_limit=body.candidate_limit,
        campaign_seconds=body.campaign_seconds, candidate_seconds=body.candidate_seconds,
        evidence_requirements=plan.evidence_requirements,
    )
    result.valid = True
    result.blockers = tuple(blockers)
    return result
