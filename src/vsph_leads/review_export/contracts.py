"""Versioned, explicit local export requests. No implicit all-record selection."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from ..qualification.contracts import Id

MAX_OPPORTUNITIES = 50
MAX_EVIDENCE = 256
MAX_CONTACTS = 100
MAX_SNAPSHOT_BYTES = 512 * 1024
MAX_EXPORT_BYTES = 4 * 1024 * 1024

Disposition = Literal['pending', 'approved', 'rejected', 'deferred']
Format = Literal['csv', 'xlsx', 'json']
Digest = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{64}$')]


class Filters(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    company_id: Id | None = None
    outcome: Literal['qualified', 'inconclusive', 'rejected'] | None = None
    human_review: Disposition | None = None
    saved: bool | None = None


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    schema_version: Literal[1] = 1
    selection_mode: Literal['selected', 'filtered']
    opportunity_ids: list[Id] = Field(default_factory=list, max_length=MAX_OPPORTUNITIES)
    filters: Filters | None = None
    format: Format = 'csv'
    include_contacts: bool = False

    @model_validator(mode='after')
    def selection(self):
        if self.selection_mode == 'selected':
            if not self.opportunity_ids or self.filters is not None:
                raise ValueError('Select exact opportunity IDs without filters')
            if len(set(self.opportunity_ids)) != len(self.opportunity_ids):
                raise ValueError('Duplicate opportunity IDs')
        elif self.filters is None or self.opportunity_ids:
            raise ValueError('Filtered selection requires explicit filters and no IDs')
        return self


class ExportConfirmation(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    request: ExportRequest
    preview_digest: Digest
    confirmed: bool = False
    contacts_confirmed: bool = False

    @model_validator(mode='after')
    def explicit_confirmation(self):
        if not self.confirmed:
            raise ValueError('Explicit export confirmation required')
        if self.contacts_confirmed != self.request.include_contacts:
            raise ValueError('Contact inclusion must be explicitly confirmed and match the preview')
        return self
