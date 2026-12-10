"""Typed durable-run contracts: immutable snapshots, jobs, checkpoints, events."""
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..http_audit.checks import Fixture
from ..browser_audit.capture import BrowserTarget, Fixture as BrowserFixture
from ..adaptive_research.steps import Evidence, State, Usage
from ..adaptive_research.decisions import Provider
from ..provider_settings.adapters import Preflight
from ..skill_draft.registry import DraftRequest

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]
RunStatus = Literal['queued', 'running', 'cancelling', 'recoverable',
                    'completed', 'partial', 'cancelled', 'failed']
JobState = Literal['queued', 'leased', 'running', 'succeeded',
                   'failed', 'cancelled', 'recoverable']
AuditOutcome = Literal['completed', 'partial', 'blocked', 'error']
ContactScenario = Literal['positive', 'ambiguous', 'missing', 'blocked']
EventType = Literal['RUN_QUEUED', 'RUN_STARTED', 'RUN_CANCELLING', 'RUN_RECOVERABLE',
                    'RECOVERY_STARTED', 'JOB_LEASED', 'CHECKPOINT_SAVED',
                    'TOOL_STARTED', 'TOOL_COMPLETED', 'TOOL_FAILED',
                    'MODEL_REQUESTED', 'MODEL_COMPLETED', 'MODEL_FAILED', 'ACTION_DENIED',
                    'JOB_TERMINATED', 'RUN_TERMINATED']
TERMINAL_RUNS = frozenset({'completed', 'partial', 'cancelled', 'failed'})
TERMINAL_JOBS = frozenset({'succeeded', 'failed', 'cancelled'})


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class BudgetLimits(Frozen):
    model_config = ConfigDict(extra='forbid', strict=True)
    model_decisions: int = Field(0, ge=0, le=8)
    tool_calls: int = Field(1, ge=0, le=12)
    http_requests: int = Field(8, ge=0, le=500)


class BudgetUsage(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    model_decisions: int = Field(0, ge=0)
    tool_calls: int = Field(0, ge=0)
    http_requests: int = Field(0, ge=0)


class RunConfig(Frozen):
    """Frozen at draft save and copied unchanged onto every run."""
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal[1] = 1
    handler: Literal['synthetic_http_audit_v1'] = 'synthetic_http_audit_v1'
    company_id: Id
    business_name: str | None
    website_target: str
    fixture: Fixture
    request_limit: int = Field(ge=0, le=12)
    skill_id: str
    skill_version: int
    effective: dict[str, Any]
    policy_version: Literal['synthetic-http-v1'] = 'synthetic-http-v1'
    catalog_version: Literal['http-v1'] = 'http-v1'
    limits: BudgetLimits


class ContactRunConfig(Frozen):
    """Frozen contact-research configuration; synthetic fixture replay only."""
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal[1] = 1
    handler: Literal['synthetic_contact_research_v1'] = 'synthetic_contact_research_v1'
    company_id: Id
    business_name: str | None
    website_target: str
    scenario: ContactScenario
    page_limit: int = Field(ge=1, le=16)
    skill_id: str
    skill_version: int
    effective: dict[str, Any]
    policy_version: Literal['synthetic-contact-v1'] = 'synthetic-contact-v1'
    catalog_version: Literal['contact-v1'] = 'contact-v1'
    limits: BudgetLimits


class AdaptiveRunConfig(Frozen):
    """Explicitly selected synthetic model replay over one frozen HTTP audit."""
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal[1] = 1
    handler: Literal['synthetic_adaptive_research_v1'] = 'synthetic_adaptive_research_v1'
    company_id: Id
    business_name: str | None
    website_target: str
    audit_id: Id
    provider: Provider
    model_id: Literal['fixture-openai-v1', 'fixture-ollama-v1']
    scope: tuple[Evidence, ...] = Field(max_length=32)
    preflight: Preflight
    skill_id: Literal['deep_investigation'] = 'deep_investigation'
    skill_version: Literal[1] = 1
    effective: dict[str, Any]
    policy_version: Literal['synthetic-adaptive-v1'] = 'synthetic-adaptive-v1'
    catalog_version: Literal['http-v1'] = 'http-v1'
    limits: BudgetLimits
    evidence: Literal['mocked'] = 'mocked'


class BrowserRunConfig(Frozen):
    """Internal campaign-only offline browser job over exact HTTP evidence."""
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal[1] = 1
    handler: Literal['synthetic_browser_audit_v1'] = 'synthetic_browser_audit_v1'
    company_id: Id
    business_name: str | None
    website_target: BrowserTarget
    http_audit_id: Id
    http_evidence_id: Id
    fixture: BrowserFixture
    skill_id: Literal['campaign_browser'] = 'campaign_browser'
    skill_version: Literal[1] = 1
    effective: dict[str, Any]
    policy_version: Literal['offline-fixture-v1'] = 'offline-fixture-v1'
    catalog_version: Literal['browser-v1'] = 'browser-v1'
    limits: BudgetLimits


RunConfigValue = RunConfig | ContactRunConfig | AdaptiveRunConfig | BrowserRunConfig


class SaveDraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    draft: DraftRequest
    fixture: Fixture = 'healthy'
    request_limit: int = Field(8, ge=0, le=12)
    scenario: ContactScenario = 'positive'
    page_limit: int = Field(8, ge=1, le=16)


class StartRunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    confirmed: bool = False


class DraftRead(BaseModel):
    id: str
    company_id: str
    created_at: datetime
    config: RunConfigValue


class Checkpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    phase: Literal['intent', 'result']
    audit_request_id: str
    audit_id: str | None = None
    audit_status: AuditOutcome | None = None


class ContactCheckpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    phase: Literal['intent', 'result']
    contact_request_id: str
    contact_run_id: str | None = None
    contact_status: AuditOutcome | None = None


class JobResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    audit_id: str
    audit_status: AuditOutcome
    requests_used: int = Field(ge=0)
    measured_checks: int = Field(ge=0)
    intended_checks: int = Field(ge=0)

    @property
    def outcome(self) -> AuditOutcome:
        return self.audit_status

    def event_payload(self) -> dict[str, Any]:
        return {'audit_id': self.audit_id, 'audit_status': self.audit_status,
                'requests_used': self.requests_used}


class ContactJobResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    contact_run_id: str
    contact_status: AuditOutcome
    requests_used: int = Field(ge=0)
    supported_count: int = Field(ge=0)
    unknown_count: int = Field(ge=0)

    @property
    def outcome(self) -> AuditOutcome:
        return self.contact_status

    def event_payload(self) -> dict[str, Any]:
        return {'contact_run_id': self.contact_run_id,
                'contact_status': self.contact_status,
                'requests_used': self.requests_used}


class AdaptiveCheckpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    adaptive_state: State


class BaselineComparison(Frozen):
    model_config = ConfigDict(extra='forbid', strict=True)
    rule_version: Literal['measured-findings-v1'] = 'measured-findings-v1'
    termination: Literal['deterministic_complete'] = 'deterministic_complete'
    supported: tuple[Id, ...]
    omitted_by_model: tuple[Id, ...]
    additional_by_model: tuple[Id, ...]
    unmeasured: tuple[Id, ...]
    model_decisions: Literal[0] = 0
    tool_calls: Literal[0] = 0
    http_requests: Literal[0] = 0
    evidence_reference_valid: Literal[True] = True
    quality_claim: Literal[False] = False


class AdaptiveJobResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    adaptive_status: Literal['completed', 'partial', 'error']
    audit_id: Id
    provider: Provider
    model_id: str
    evidence: Literal['mocked'] = 'mocked'
    reason: str
    findings: tuple[Id, ...]
    baseline_findings: tuple[Id, ...]
    comparison: BaselineComparison
    observed: tuple[Id, ...]
    unknowns: tuple[Id, ...]
    unobserved: tuple[Id, ...]
    model_usage: Usage
    tool_usage: Usage
    requests_used: Literal[0] = 0

    @property
    def outcome(self) -> AuditOutcome:
        return self.adaptive_status

    def event_payload(self) -> dict[str, Any]:
        return {'adaptive_status': self.adaptive_status, 'reason': self.reason,
                'audit_id': self.audit_id, 'findings': list(self.findings)}


class BrowserCheckpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    phase: Literal['browser_intent', 'browser_result']
    browser_request_id: Id
    browser_audit_id: Id | None = None


class BrowserJobResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    browser_audit_id: Id
    http_audit_id: Id
    browser_status: Literal['completed', 'partial', 'error']
    requests_used: Literal[0] = 0
    captures: int = Field(ge=0, le=2)

    @property
    def outcome(self) -> AuditOutcome:
        return self.browser_status

    def event_payload(self) -> dict[str, Any]:
        return {'browser_audit_id': self.browser_audit_id, 'http_audit_id': self.http_audit_id,
                'browser_status': self.browser_status, 'captures': self.captures}


JobResultValue = JobResult | ContactJobResult | AdaptiveJobResult | BrowserJobResult
CheckpointValue = Checkpoint | ContactCheckpoint | AdaptiveCheckpoint | BrowserCheckpoint


class JobRead(BaseModel):
    id: str
    state: JobState
    attempt: int
    lease_owner: str | None
    lease_expires_at: datetime | None
    checkpoint: CheckpointValue | None
    result: JobResultValue | None
    stop_reason: str | None


class RunRead(BaseModel):
    id: str
    draft_id: str
    company_id: str
    config: RunConfigValue
    status: RunStatus
    stop_reason: str | None
    budget: BudgetUsage
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    last_sequence: int
    job: JobRead


class DraftPage(BaseModel):
    items: list[DraftRead]
    total: int
    limit: int
    offset: int


class RunPage(BaseModel):
    items: list[RunRead]
    total: int
    limit: int
    offset: int


class EventRead(BaseModel):
    event_id: str
    sequence: int
    event_type: EventType
    job_id: str | None
    attempt: int | None
    created_at: datetime
    payload: dict[str, Any]


class EventBatch(BaseModel):
    items: list[EventRead]
    status: RunStatus
    terminal: bool
