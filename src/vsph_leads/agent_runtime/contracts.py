"""Contracts for the provider-independent discovery runtime (experiment)."""
from datetime import datetime
import re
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


PROVIDER_FAILURE_REASONS = frozenset({
    'provider_auth_failed', 'provider_permission_denied', 'provider_model_not_found',
    'provider_request_invalid', 'provider_rate_limited', 'provider_timeout',
    'provider_connection_failed', 'provider_unavailable', 'provider_response_invalid', 'provider_error',
})


def provider_failure_reason(error: Exception | str) -> str:
    """Classify our transport's bounded error markers, never return raw provider text."""
    text = str(error).removeprefix('provider_error: ')
    if text in PROVIDER_FAILURE_REASONS:
        return text
    match = re.match(r'^HTTP (\d{3})(?:$|[: ])', text)
    if match:
        code = int(match.group(1))
        return {400: 'provider_request_invalid', 401: 'provider_auth_failed',
                403: 'provider_permission_denied', 404: 'provider_model_not_found',
                408: 'provider_timeout', 422: 'provider_request_invalid',
                429: 'provider_rate_limited', 504: 'provider_timeout'}.get(
                    code, 'provider_unavailable' if code >= 500 else 'provider_error')
    if text == 'TimeoutError':
        return 'provider_timeout'
    if text == 'provider connection error':
        return 'provider_connection_failed'
    if text.startswith(('malformed ', 'model returned neither ', 'provider finish reason:', 'provider response too large')):
        return 'provider_response_invalid'
    return 'provider_error'


class SearchBackendUnavailable(Exception):
    """Configured SearXNG service could not produce a valid JSON response."""
