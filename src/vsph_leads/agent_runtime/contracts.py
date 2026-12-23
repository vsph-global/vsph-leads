"""Contracts for the provider-independent discovery runtime (experiment)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RunLimits(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    max_steps: int = Field(default=8, ge=1, le=32)
    max_tool_calls: int = Field(default=12, ge=0, le=64)
    max_no_progress: int = Field(default=2, ge=1, le=8)


class ToolSpec(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str
    description: str
    input_schema: dict[str, Any]
    version: str = '1'


class ActionProposal(BaseModel):
    """Model-proposed tool call; executed only after runtime validation."""
    model_config = ConfigDict(extra='forbid')
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    provider_meta: dict[str, Any] = Field(default_factory=dict)


class ModelRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    model: str
    messages: list[dict[str, Any]]
    tools: list[ToolSpec]
    step: int
    limits: RunLimits


class ModelResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    actions: list[ActionProposal] = Field(default_factory=list)
    final: dict[str, Any] | None = None
    usage: dict[str, int] = Field(default_factory=dict)
    provider_call_id: str | None = None
    finish_reason: str = 'stop'


class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    tool: str
    source_url: str | None = None
    excerpt: str = ''
    observed_at: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['ok', 'error', 'denied'] = 'ok'
    data: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    error: str | None = None


class RunResult(BaseModel):
    status: Literal['completed', 'failed', 'cancelled']
    reason: str | None = None
    final: dict[str, Any] | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    steps: int = 0
    tool_calls: int = 0
    events: list[dict[str, Any]] = Field(default_factory=list)


class ProviderError(Exception):
    """Provider call failed; the runtime stops, it never switches provider."""


class SearchBackendUnavailable(Exception):
    """Configured SearXNG service could not produce a valid JSON response."""
