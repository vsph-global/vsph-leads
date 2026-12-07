from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]


class Seed(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    business_name: Text | None = None
    website_url: Url | None = None
    industry: Text | None = None
    city: Text | None = None
    region: Text | None = None
    country: Text | None = None
    source_url: Url | None = None
    attribution: Text = 'Synthetic operator seed'

    @field_validator('website_url', 'source_url')
    @classmethod
    def synthetic_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(c.isspace() or ord(c) < 32 for c in value) or '\\' in value:
            raise ValueError('Invalid URL')
        try:
            parts = urlsplit(value)
            host = parts.hostname or ''
            port = parts.port
        except ValueError as exc:
            raise ValueError('Invalid URL') from exc
        if (parts.scheme not in ('http', 'https') or not host.endswith('.test')
                or parts.username is not None or parts.password is not None
                or port not in (None, 80 if parts.scheme == 'http' else 443)):
            raise ValueError('Only synthetic HTTP(S) .test URLs are permitted')
        return urlunsplit((parts.scheme, host, parts.path or '/', parts.query, ''))

    @model_validator(mode='after')
    def identity_hint(self):
        if self.business_name is None and self.website_url is None:
            raise ValueError('A business name or website URL is required')
        return self


class IdentityRead(BaseModel):
    id: str
    business_name: str | None
    identity_status: Literal['unresolved'] = 'unresolved'
    website_url: str | None
    website_status: Literal['candidate_unverified', 'not_discovered']
    industry: str | None
    city: str | None
    region: str | None
    country: str | None


class EvidenceRead(BaseModel):
    id: str
    company_id: str
    source_type: Literal['synthetic_seed'] = 'synthetic_seed'
    source_url: str | None
    attribution: str
    observed_at: datetime
    verification_status: Literal['unverified'] = 'unverified'


class CompanyRead(IdentityRead):
    evidence: list[EvidenceRead]


class ImportResult(BaseModel):
    created: bool
    business: CompanyRead


class CompanyPage(BaseModel):
    items: list[CompanyRead]
    total: int
    limit: int
    offset: int
