"""Typed durable-run contracts: immutable snapshots, jobs, checkpoints, events."""
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..http_audit.checks import Fixture
from ..skill_draft.registry import DraftRequest

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]
RunStatus = Literal['queued', 'running', 'cancelling', 'recoverable',
                    'completed', 'partial', 'cancelled', 'failed']
JobState = Literal['queued', 'leased', 'running', 'succeeded',
                   'failed', 'cancelled', 'recoverable']
AuditOutcome = Literal['completed', 'partial', 'blocked', 'error']
EventType = Literal['RUN_QUEUED', 'RUN_STARTED', 'RUN_CANCELLING', 'RUN_RECOVERABLE',
                    'RECOVERY_STARTED', 'JOB_LEASED', 'CHECKPOINT_SAVED',
                    'TOOL_STARTED', 'TOOL_COMPLETED', 'TOOL_FAILED',
                    'JOB_TERMINATED', 'RUN_TERMINATED']
TERMINAL_RUNS = frozenset({'completed', 'partial', 'cancelled', 'failed'})
TERMINAL_JOBS = frozenset({'succeeded', 'failed', 'cancelled'})


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class BudgetLimits(Frozen):
    model_config = ConfigDict(extra='forbid', strict=True)
    model_decisions: int = Field(0, ge=0, le=8)
    tool_calls: int = Field(1, ge=0, le=12)
    http_requests: int = Field(8, ge=0, le=12)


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


class SaveDraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    draft: DraftRequest
    fixture: Fixture = 'healthy'
    request_limit: int = Field(8, ge=0, le=12)


class StartRunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    confirmed: bool = False


class DraftRead(BaseModel):
    id: str
    company_id: str
    created_at: datetime
    config: RunConfig


class Checkpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    phase: Literal['intent', 'result']
    audit_request_id: str
    audit_id: str | None = None
    audit_status: AuditOutcome | None = None


class JobResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    audit_id: str
    audit_status: AuditOutcome
    requests_used: int = Field(ge=0)
    measured_checks: int = Field(ge=0)
    intended_checks: int = Field(ge=0)


class JobRead(BaseModel):
    id: str
    state: JobState
    attempt: int
    lease_owner: str | None
    lease_expires_at: datetime | None
    checkpoint: Checkpoint | None
    result: JobResult | None
    stop_reason: str | None


class RunRead(BaseModel):
    id: str
    draft_id: str
    company_id: str
    config: RunConfig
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
