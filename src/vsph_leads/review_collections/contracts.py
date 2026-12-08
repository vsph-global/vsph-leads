"""Typed review-collections contracts: human review of qualified opportunities, separate from classification."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]

ReviewDisposition = Literal['saved', 'unsaved', 'approved', 'rejected', 'deferred']
REQUIRED_REASON = frozenset({'approved', 'rejected', 'deferred'})


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    disposition: ReviewDisposition
    reason: str | None = None
    operator: Id


class ReviewRead(BaseModel):
    id: str
    opportunity_id: Id
    company_id: Id
    disposition: ReviewDisposition
    reason: str | None
    operator: Id
    created_at: datetime


class ReviewPage(BaseModel):
    items: list[ReviewRead]
    total: int
    limit: int
    offset: int


class OpportunityIdRead(BaseModel):
    opportunity_id: Id
