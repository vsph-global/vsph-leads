"""Bounded, offline recorded-source acquisition. No external transport."""
from datetime import datetime, timedelta
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import NAMESPACE_URL, uuid5
import json

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .contracts import Seed, Text, Url

SOURCE_ID = 'synthetic_directory_v1'
POLICY_VERSION = 'recorded-only-v1'
Status = Literal['ok', 'empty', 'partial', 'blocked', 'quota_exhausted', 'policy_denied', 'error', 'unknown']


def stable_id(kind: str, *parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, 'vsph:' + kind + ':v1:' + json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(',', ':'))))


class SourceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    source_id: Text = SOURCE_ID
    query: Text
    city: Text | None = None
    industry: Text | None = None
    cursor: int = Field(default=0, ge=0, le=20)
    candidate_limit: int = Field(default=20, ge=1, le=20)
    request_limit: int = Field(default=1, ge=0, le=1)
    confirmed: bool = False

    @field_validator('query', 'city', 'industry')
    @classmethod
    def normalize(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = ' '.join(value.split()).casefold()
        if not 1 <= len(normalized) <= 200:
            raise ValueError('Normalized query/filter outside bounds')
        return normalized


class RecordedCandidate(Seed):
    business_name: Text
    source_url: Url
    external_id: Text
    observed_at: str
    alias_of: Text | None = None  # same approved source; never a client-supplied company ID
    website_hint_status: Literal['candidate_unverified', 'not_discovered', 'invalid_website'] = 'not_discovered'

    @model_validator(mode='before')
    @classmethod
    def normalize_website(cls, value):
        if not isinstance(value, dict):
            return value
        value = dict(value)
        raw = value.get('website_url')
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            value.update(website_url=None, website_hint_status='not_discovered')
            return value
        try:
            if not isinstance(raw, str) or len(raw) > 2048:
                raise ValueError('Invalid website hint')
            hint = raw.strip()
            if '://' not in hint:
                hint = 'https://' + hint
            hint = Seed.synthetic_url(hint)
            parts = urlsplit(hint)
            # Only the recorded adapter drops recognized marketing tracking parameters.
            query = urlencode([(key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
                               if not key.casefold().startswith('utm_') and key.casefold() not in ('gclid', 'fbclid')])
            hint = urlunsplit((parts.scheme, parts.netloc, parts.path, query, ''))
            value.update(website_url=hint, website_hint_status='candidate_unverified')
        except ValueError:
            value.update(website_url=None, website_hint_status='invalid_website')
        return value

    @field_validator('observed_at')
    @classmethod
    def utc_time(cls, value: str) -> str:
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() != timedelta(0):
            raise ValueError('UTC timestamp required')
        return timestamp.isoformat()

    @model_validator(mode='after')
    def validate_reference(self):
        if self.alias_of == self.external_id:
            raise ValueError('Self-referential alias')
        return self


class Acquisition(BaseModel):
    status: Status
    candidates: list[RecordedCandidate] = Field(default_factory=list)
    rejections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    next_cursor: int | None = None
    requests_used: int = 0


class SourceResult(BaseModel):
    run_id: str
    source_id: str
    query: str
    policy_version: str = POLICY_VERSION
    status: Status
    company_ids: list[str] = Field(default_factory=list)
    candidate_count: int = 0
    rejections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    next_cursor: int | None = None
    requests_used: int = 0
    request_limit: int
    candidate_limit: int
    city: str | None = None
    industry: str | None = None
    cursor: int


# Fixed source recordings, not a real directory or live search. Explicit alias claims
# are part of this trusted synthetic corpus, not arbitrary operator input.
def _row(external_id: str, name: str, city: str, website: str | None, **extra) -> dict:
    return dict(external_id=external_id, business_name=name, city=city,
                industry='Manufacturing', website_url=website,
                source_url=f'https://directory.example.test/records/{external_id}',
                observed_at='2026-12-04T09:15:00Z',
                attribution='Synthetic directory recording (fictional)', **extra)


_FIRST = _row('forge-001', 'North Forge (fictional)', 'Sample North', 'SHARED.example.test?utm_source=fixture#top')
_ALIAS = _row('forge-alias', 'North Forge Works (fictional)', 'Sample North', 'https://shared.example.test/', alias_of='forge-001')
_OTHER = _row('forge-002', 'North Forge (fictional)', 'Sample South', 'https://shared.example.test/')
_REFRESH = {**_FIRST, 'observed_at': '2026-12-05T09:15:00Z', 'website_url': 'https://conflict.example.test/'}
_RECORDINGS: dict[str, tuple[Status, list[dict]]] = {
    'forge': ('ok', [_FIRST, _ALIAS, _OTHER]),
    'campaign demo': ('ok', [
        _row('campaign-lumen', 'Lumen Tools (fictional)', 'Sample North', 'https://lumen-tools.example.test/'),
        _row('campaign-lumen-alias', 'Lumen Toolworks (fictional)', 'Sample North',
             'https://lumen-tools.example.test/', alias_of='campaign-lumen'),
        _row('campaign-cedar', 'Cedar Instruments (fictional)', 'Sample South', 'https://cedar-instruments.example.test/'),
        _row('campaign-sable', 'Sable Components (fictional)', 'Sample North', 'https://sable-components.example.test/'),
        _row('campaign-unresolved', 'Quartz Supply (fictional)', 'Sample South', None),
    ]),
    'forge refresh': ('ok', [_REFRESH]),
    'missing website': ('ok', [_row('no-site', 'Sample Tools (fictional)', 'Sample North', None)]),
    'invalid website': ('ok', [_row('invalid-site', 'Sample Invalid Site (fictional)', 'Sample North', 'file:///not-a-site')]),
    'partial': ('partial', [_row('partial-001', 'Sample Parts (fictional)', 'Sample North', None), {'external_id': 'invalid'}]),
    'alias conflict': ('ok', [_row('conflict-alias', 'Other Forge (fictional)', 'Sample South', 'https://other.example.test/', alias_of='forge-001')]),
    'empty': ('empty', []), 'blocked': ('blocked', []), 'quota': ('quota_exhausted', []),
    'error': ('error', []), 'unknown': ('unknown', []),
}


class RecordedSourceAdapter:
    def acquire(self, request: SourceRequest) -> Acquisition:
        # Runtime-owned policy. The caller cannot enable an unreviewed source.
        if request.source_id != SOURCE_ID or not request.confirmed:
            return Acquisition(status='policy_denied', limitations=['Only explicitly confirmed synthetic directory replay is authorized.'])
        if request.request_limit == 0:
            return Acquisition(status='quota_exhausted', limitations=['Request budget is zero; recording was not accessed.'])
        recording = _RECORDINGS.get(request.query)
        if recording is None:
            return Acquisition(status='unknown', requests_used=1, limitations=['No recording for this query; coverage unknown.'])
        status, raw = recording
        limitations = ['Synthetic recorded response only; no live requests or real coverage.']
        if status not in ('ok', 'partial', 'empty'):
            return Acquisition(status=status, limitations=limitations, requests_used=1)
        candidates, rejections = [], []
        for index, row in enumerate(raw):
            try:
                candidate = RecordedCandidate.model_validate(row)
            except ValidationError:
                rejections.append(f'Record {index + 1}: invalid recorded candidate')
                continue
            if ((request.city is not None and (candidate.city or '').casefold() != request.city)
                    or (request.industry is not None and (candidate.industry or '').casefold() != request.industry)):
                continue
            if candidate.website_hint_status == 'invalid_website':
                rejections.append(f'Record {index + 1}: invalid website hint; business retained')
            candidates.append(candidate)
        if request.cursor > len(candidates) or (request.cursor > 0 and request.cursor == len(candidates)):
            return Acquisition(status='error', requests_used=1, limitations=limitations + ['Cursor outside recorded result set.'])
        page = candidates[request.cursor:request.cursor + request.candidate_limit]
        end = request.cursor + len(page)
        next_cursor = end if end < len(candidates) else None
        if next_cursor is not None:
            limitations.append('More recorded candidates available; explicitly request the next cursor.')
        return Acquisition(status='partial' if rejections or status == 'partial' or next_cursor is not None else ('ok' if page else 'empty'),
                           candidates=page, rejections=rejections, limitations=limitations,
                           next_cursor=next_cursor, requests_used=1)
