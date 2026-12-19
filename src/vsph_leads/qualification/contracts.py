"""Canonical provisional opportunity read contract, synthetic scope only."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .rules import QualificationRulesSnapshot
from .scoring import Confidence, Gate, GateStatus, Outcome, Priority

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]


class EvaluateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    confirmed: bool = False
    http_audit_id: Id | None = None
    browser_audit_id: Id | None = None
    adaptive_run_id: Id | None = None


class EvidenceRef(BaseModel):
    id: str
    company_id: str
    kind: Literal['identity', 'http', 'browser', 'contact']
    parent_id: str | None = None
    source_url: str | None
    captured_at: datetime
    status: str
    coverage: str | None = None
    observation: str
    limitation: str
    check_id: str | None = None
    version: str | None = None
    viewport: str | None = None
    artifact_id: str | None = None


class GateRead(BaseModel):
    gate: Gate
    status: GateStatus
    reason: str
    evidence_ids: list[str]


class FactorRead(BaseModel):
    name: str
    weight: int
    value: int | None
    rationale: str
    evidence_ids: list[str]


class AuditScopeRead(BaseModel):
    id: str
    kind: Literal['http', 'browser']
    status: str
    measured_checks: int
    intended_checks: int
    completed_at: datetime


class OpportunityRead(BaseModel):
    schema_version: Literal[1] = 1
    id: str
    assessment_id: str
    company_id: str
    business_name: str | None
    scope: Literal['synthetic_only'] = 'synthetic_only'
    service_id: Literal['website-modernization'] = 'website-modernization'
    service_label: str = 'Website modernization (provisional)'
    rubric_version: str
    qualification_rules: QualificationRulesSnapshot | None = None
    policy_version: Literal['synthetic-qualification-v1'] = 'synthetic-qualification-v1'
    mapping_version: Literal['fixture-service-map-v1'] = 'fixture-service-map-v1'
    outcome: Outcome
    priority: Priority
    lower: float
    upper: float
    coverage: int
    gates: list[GateRead]
    factors: list[FactorRead]
    evidence: list[EvidenceRef]
    website_health: list[AuditScopeRead]
    service_rationale: str
    confidence: Confidence
    confidence_reason: str
    sales_intent: Literal['inferred_need', 'unknown', 'contradictory']
    contact_availability: Literal['supported_channel', 'unknown']
    review_state: Literal['pending'] = 'pending'
    adaptive_run_id: str | None
    adaptive_findings: list[str]
    contact_run_id: str | None
    contact_run_status: str | None
    evidence_recency: datetime | None
    evaluated_at: datetime
    limitations: list[str]


class OpportunityPage(BaseModel):
    items: list[OpportunityRead]
    company_industries: dict[str, str | None] = Field(default_factory=dict)
    total: int = Field(ge=0)
    limit: int
    offset: int
