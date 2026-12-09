"""Additive browser-v1 evidence contract; HTTP-v1 stays unchanged."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from ..http_audit.contracts import Eligibility, Id
from ..http_audit.checks import Status
from .capture import BrowserTarget, Fixture, MAX_PNG, fixture_allowed

Viewport = Literal['desktop','mobile']


class BrowserRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Id
    http_audit_id: Id
    http_evidence_id: Id
    confirmed: bool = False
    fixture: Fixture = 'healthy'


class NavigationRead(BaseModel):
    url: str = Field(max_length=2048)
    status: Status
    reason: str = Field(max_length=256)


class Measurement(BaseModel):
    viewport: Viewport
    width: int
    height: int
    mobile_emulation: bool
    browser_version: str = Field(max_length=100)
    playwright_version: str = Field(max_length=100)
    captured_at: datetime
    source_url: BrowserTarget
    elapsed_ms: int = Field(ge=0, le=60000)
    denied_requests: int = Field(ge=0,le=16)
    client_width: int = Field(ge=1,le=10000)
    scroll_width: int = Field(ge=1,le=10000)
    inner_width: int = Field(ge=1,le=10000)
    visual_width: int = Field(ge=1,le=10000)
    viewport_meta: bool
    scrollable_containers: int = Field(ge=0,le=100)
    resource_entries: int = Field(ge=0,le=100)
    hostile_script_executed: Literal[False]
    enquiry_visible: bool
    sampled_navigation: list[NavigationRead] = Field(max_length=12)

    @model_validator(mode='after')
    def profile(self):
        expected = (1366,768,False) if self.viewport=='desktop' else (390,844,True)
        if (self.width,self.height,self.mobile_emulation)!=expected:
            raise ValueError('Unexpected viewport profile')
        if self.captured_at.utcoffset() is None or self.captured_at.utcoffset().total_seconds()!=0:
            raise ValueError('Capture must use UTC')
        return self


class ArtifactRead(BaseModel):
    id: Id
    audit_id: Id
    company_id: Id
    viewport: Viewport
    captured_at: datetime
    content_type: Literal['image/png'] = 'image/png'
    byte_size: int = Field(gt=0,le=MAX_PNG)
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


class BrowserObservation(BaseModel):
    evidence_id: Id
    audit_id: Id
    company_id: Id
    check_id: Literal['A-06','A-07','A-08','A-09','A-10']
    check_version: Literal['browser-v1'] = 'browser-v1'
    viewport: Viewport
    status: Status
    source_url: BrowserTarget
    captured_at: datetime
    excerpt: str = Field(max_length=512)
    limitation: str = Field(max_length=512)
    coverage: Literal['measured_fixture','unmeasured']
    artifact_id: Id


class CaptureRead(BaseModel):
    measurement: Measurement
    artifact: ArtifactRead
    observations: list[BrowserObservation] = Field(min_length=5,max_length=5)

    @model_validator(mode='after')
    def evidence_scope(self):
        m,a=self.measurement,self.artifact
        if (m.viewport,m.captured_at)!=(a.viewport,a.captured_at):
            raise ValueError('Artifact capture mismatch')
        if {o.check_id for o in self.observations}!={'A-06','A-07','A-08','A-09','A-10'}:
            raise ValueError('Incomplete browser check catalog')
        if len({o.evidence_id for o in self.observations})!=5:
            raise ValueError('Duplicate evidence IDs')
        for o in self.observations:
            if (o.audit_id,o.company_id,o.artifact_id,o.viewport,o.captured_at,o.source_url)!=(a.audit_id,a.company_id,a.id,a.viewport,a.captured_at,m.source_url):
                raise ValueError('Browser evidence scope mismatch')
        return self


class BrowserAuditRead(BaseModel):
    id: Id
    company_id: Id
    http_audit_id: Id
    http_evidence_id: Id
    website_target: BrowserTarget
    fixture: Fixture
    stage: Literal['browser'] = 'browser'
    catalog_version: Literal['browser-v1'] = 'browser-v1'
    policy_version: Literal['offline-fixture-v1'] = 'offline-fixture-v1'
    started_at: datetime
    completed_at: datetime
    status: Literal['completed','partial','error']
    limitations: list[str] = Field(max_length=10)
    captures: list[CaptureRead] = Field(max_length=2)

    @model_validator(mode='after')
    def capture_scope(self):
        if not fixture_allowed(self.fixture, self.website_target):
            raise ValueError('Browser fixture and target mismatch')
        if self.completed_at<self.started_at:
            raise ValueError('Invalid audit timestamps')
        if self.status=='error':
            if self.captures: raise ValueError('Unexpected failed audit captures')
        elif {c.measurement.viewport for c in self.captures}!={'desktop','mobile'}:
            raise ValueError('Both viewport captures required')
        for c in self.captures:
            if (c.artifact.audit_id,c.artifact.company_id,c.measurement.source_url)!=(self.id,self.company_id,self.website_target):
                raise ValueError('Foreign browser capture')
        return self


class BrowserPage(BaseModel):
    eligibility: Eligibility
    items: list[BrowserAuditRead] = Field(max_length=20)
    total: int
    limit: int
    offset: int
