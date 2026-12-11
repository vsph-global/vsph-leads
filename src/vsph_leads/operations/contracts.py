"""Typed local operations contracts: backup/restore, schedules, health."""
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]

ScheduleStatus = Literal['enabled', 'disabled']
MissedPolicy = Literal['skip', 'catchup']


class Schedule(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: Id
    campaign_id: Id
    campaign_revision: int = Field(ge=1)
    timezone: str = 'UTC'
    recurrence: str  # e.g. 'daily 02:00'
    status: ScheduleStatus = 'enabled'
    last_due: datetime | None = None
    next_due: datetime | None = None
    missed_policy: MissedPolicy = 'skip'
    last_outcome: str | None = None
    created_at: datetime


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    campaign_id: Id
    campaign_revision: int = Field(ge=1)
    timezone: str = 'UTC'
    recurrence: str
    missed_policy: MissedPolicy = 'skip'


class BackupResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    backup_id: Id
    database_path: str
    database_hash: str
    artifact_manifest: list[dict[str, Any]] = Field(default_factory=list)
    schema_version: str
    captured_at: datetime
    size_bytes: int


class RestoreResult(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    restored_from: str
    restored_to: str
    database_hash: str
    schema_version: str
    validated: bool
    recovered_jobs: int = 0
    restored_at: datetime


class HealthComponent(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: str
    status: Literal['ok', 'warn', 'fail']
    detail: str


class HealthView(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    status: Literal['ok', 'warn', 'fail']
    checks: list[HealthComponent]
    checked_at: datetime


class ScheduleOccurrence(BaseModel):
    id: Id
    schedule_id: Id
    intended_at: datetime
    processed_at: datetime
    outcome: str
    reason: str
    campaign_run_id: Id | None = None
    next_due: datetime | None = None
