from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from .checks import Fixture, Status

Id = Annotated[str, StringConstraints(min_length=1,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')]

class AuditRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    confirmed: bool = False
    fixture: Fixture = 'healthy'
    request_limit: int = Field(8,ge=0,le=12)

class Eligibility(BaseModel):
    status: Literal['supported_fixture','candidate_unverified','conflicting_website','missing_website','ambiguous_identity','policy_denied']
    target: str | None = None
    reason: str

class ObservationRead(BaseModel):
    evidence_id: str
    audit_id: str
    company_id: str
    check_id: str
    check_version: Literal['http-v1'] = 'http-v1'
    status: Status
    source_url: str
    captured_at: datetime
    excerpt: str
    limitation: str
    coverage: Literal['measured_fixture','unmeasured']

class AuditRead(BaseModel):
    id: str
    company_id: str
    website_target: str
    fixture: Fixture
    policy_version: Literal['synthetic-http-v1'] = 'synthetic-http-v1'
    catalog_version: Literal['http-v1'] = 'http-v1'
    started_at: datetime
    completed_at: datetime
    status: Literal['completed','partial','blocked','error']
    requests_used: int
    request_limit: int
    recorded_elapsed_ms: int
    recorded_bytes: int
    measured_checks: int
    intended_checks: int
    limitations: list[str]
    observations: list[ObservationRead]

class AuditPage(BaseModel):
    eligibility: Eligibility
    items: list[AuditRead]
    total: int
    limit: int
    offset: int
