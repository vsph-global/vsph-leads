"""Read-only search and comparison projections over accepted discovery/audit models."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..http_audit.contracts import Eligibility


class FacetValue(BaseModel):
    value: str
    count: int


class Facets(BaseModel):
    industries: list[FacetValue]
    cities: list[FacetValue]
    regions: list[FacetValue]
    countries: list[FacetValue]


class LatestAudit(BaseModel):
    id: str
    status: Literal['completed', 'partial', 'blocked', 'error']
    measured_checks: int
    intended_checks: int
    completed_at: datetime
    limitations: list[str]


class Scope(BaseModel):
    q: str
    industry: str | None
    city: str | None
    region: str | None
    country: str | None
    website: Literal['candidate_unverified', 'not_discovered'] | None
    sort: Literal['name', 'city', 'industry', 'country']


class CompanySummary(BaseModel):
    id: str
    business_name: str | None
    website_url: str | None
    website_status: Literal['candidate_unverified', 'not_discovered']
    website_resolution: Literal['candidate_unverified', 'not_discovered', 'ambiguous']
    identity_resolution: Literal['unresolved', 'source_linked', 'ambiguous']
    industry: str | None
    city: str | None
    region: str | None
    country: str | None
    source_observation_count: int
    evidence_count: int
    attributions: list[str]
    source_attributions: list[str]
    eligibility: Eligibility
    latest_audit: LatestAudit | None
    latest_live_details: dict | None = Field(default=None, exclude_if=lambda v: v is None)
    latest_live_source_url: str | None = Field(default=None, exclude_if=lambda v: v is None)
    latest_live_observed_at: datetime | None = Field(default=None, exclude_if=lambda v: v is None)


class SummaryPage(BaseModel):
    items: list[CompanySummary]
    total: int
    limit: int
    offset: int
    as_of: datetime
    scope: Scope
    facets: Facets


class Comparison(BaseModel):
    as_of: datetime
    items: list[CompanySummary]
    missing: list[str]
