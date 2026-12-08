"""Typed contact-research requests, provenance records and read models."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..durable_run.contracts import AuditOutcome, ContactScenario
from ..http_audit.contracts import Eligibility

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]


class ContactRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    confirmed: bool = False
    scenario: ContactScenario = 'positive'
    page_limit: int = Field(8, ge=1, le=16)


class ContactRead(BaseModel):
    id: str
    company_id: str
    kind: Literal['channel', 'role']
    value: str
    role_rank: int
    source_url: str
    attribution: str
    captured_at: datetime
    excerpt: str
    relevance_reason: str
    limitations: list[str]
    support: Literal['supported'] = 'supported'
    freshness: Literal['fixture_recorded'] = 'fixture_recorded'
    retention: Literal['synthetic_only'] = 'synthetic_only'
    first_observed_at: datetime
    last_observed_at: datetime


class ContactUnknownRead(BaseModel):
    id: str
    company_id: str
    source_url: str
    captured_at: datetime
    excerpt: str
    reason: str
    limitations: list[str]
    retention: Literal['synthetic_only'] = 'synthetic_only'


class ContactRunRead(BaseModel):
    id: str
    company_id: str
    job_id: str
    scenario: ContactScenario
    status: AuditOutcome
    pages_used: int
    supported_count: int
    unknown_count: int
    captured_at: datetime
    limitations: list[str]


class ContactPage(BaseModel):
    eligibility: Eligibility
    items: list[ContactRead]
    unknown_items: list[ContactUnknownRead]
    total: int
    limit: int
    offset: int
    as_of: datetime | None
    latest: ContactRunRead | None
