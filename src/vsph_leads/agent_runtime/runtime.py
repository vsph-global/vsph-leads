"""Bounded provider-independent tool loop. The model proposes, the runtime executes."""
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

from pydantic import BaseModel, ValidationError

from .contracts import (
    SearchBackendUnavailable,
    ActionProposal,
    Evidence,
    ModelRequest,
    ModelResponse,
    ProviderError,
    RunLimits,
    RunResult,
    ToolResult,
    ToolSpec,
)


class Provider(Protocol):
    def complete(self, request: ModelRequest) -> ModelResponse: ...


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[[Any], ToolResult]
    version: str = '1'

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.name,
            description=self.description,
            input_schema=self.args_model.model_json_schema(),
            version=self.version,
        )


class EvidenceStore:
    """Durable evidence rows keyed by run; in-memory by default."""

    def __init__(self, path: str = ':memory:'):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            'CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, data TEXT NOT NULL)'
        )

    def save(self, run_id: str, evidence: Evidence) -> None:
        self._db.execute(
            'INSERT OR REPLACE INTO evidence (id, run_id, data) VALUES (?, ?, ?)',
            (evidence.id, run_id, evidence.model_dump_json()),
        )
        self._db.commit()

    def list(self, run_id: str) -> list[Evidence]:
        rows = self._db.execute('SELECT data FROM evidence WHERE run_id = ? ORDER BY id', (run_id,)).fetchall()
        return [Evidence.model_validate_json(row[0]) for row in rows]


class AgentRuntime:
    def __init__(
        self,
        provider: Provider,
        model: str,
        tools: list[Tool],
        limits: RunLimits | None = None,
        store: EvidenceStore | None = None,
        run_id: str | None = None,
    ):
        self.provider = provider
        self.model = model
        self.tools = {tool.name: tool for tool in tools}
        self.limits = limits or RunLimits()
        self.store = store or EvidenceStore()
        self.run_id = run_id or uuid4().hex

    def run(self, prompt: str, cancel: Callable[[], bool] | None = None) -> RunResult:
        messages: list[dict[str, Any]] = [{'role': 'user', 'content': prompt}]
        evidence: list[Evidence] = []
        events: list[dict[str, Any]] = []
        steps = tool_calls = no_progress = 0

        def finish(status: str, reason: str | None = None, final: dict[str, Any] | None = None) -> RunResult:
            return RunResult(
                status=status, reason=reason, final=final, evidence=evidence,
                steps=steps, tool_calls=tool_calls, events=events,
            )

        for step in range(1, self.limits.max_steps + 1):
            if cancel and cancel():
                return finish('cancelled', 'cancelled')
            steps = step
            request = ModelRequest(
                model=self.model, messages=[*messages], tools=[t.spec for t in self.tools.values()],
                step=step, limits=self.limits,
            )
            try:
                response = self.provider.complete(request)
            except ProviderError as exc:
                events.append({'type': 'MODEL_FAILED', 'step': step, 'error': str(exc)})
                return finish('failed', f'provider_error: {exc}')
            events.append({'type': 'MODEL_COMPLETED', 'step': step, 'actions': [a.tool for a in response.actions]})
            if response.final is not None:
                return finish('completed', None, response.final)
            if not response.actions:
                return finish('failed', 'no_action')
            messages.append({
                'role': 'assistant',
                'actions': [
                    {'id': f'call_{step}_{i}', **a.model_dump()} for i, a in enumerate(response.actions)
                ],
            })
            for i, action in enumerate(response.actions):
                if cancel and cancel():
                    return finish('cancelled', 'cancelled')
                observation, denied = self._execute(action, tool_calls, evidence, events)
                if denied == 'tool_budget':
                    return finish('failed', 'tool_budget')
                if denied == 'search_unavailable':
                    return finish('failed', 'search_unavailable')
                if denied is None:
                    tool_calls += 1
                    if observation['evidence']:
                        no_progress = 0
                    else:
                        no_progress += 1
                    if no_progress >= self.limits.max_no_progress:
                        return finish('failed', 'no_progress')
                messages.append({
                    'role': 'tool', 'tool': action.tool, 'call_id': f'call_{step}_{i}', **observation,
                })
        return finish('failed', 'step_budget')

    def _execute(
        self,
        action: ActionProposal,
        tool_calls: int,
        evidence: list[Evidence],
        events: list[dict[str, Any]],
    ) -> tuple[dict[str, Any], str | None]:
        tool = self.tools.get(action.tool)
        if tool is None:
            events.append({'type': 'ACTION_DENIED', 'tool': action.tool, 'reason': 'unknown_tool'})
            return {'status': 'denied', 'error': f'unknown tool: {action.tool}'}, 'denied'
        try:
            args = tool.args_model.model_validate(action.args)
        except ValidationError as exc:
            events.append({'type': 'ACTION_DENIED', 'tool': action.tool, 'reason': 'invalid_args'})
            return {'status': 'denied', 'error': f'invalid args: {exc.errors()}'}, 'denied'
        if tool_calls >= self.limits.max_tool_calls:
            events.append({'type': 'TOOL_BUDGET_EXCEEDED', 'tool': action.tool})
            return {'status': 'denied', 'error': 'tool budget exceeded'}, 'tool_budget'
        try:
            result = tool.handler(args)
        except SearchBackendUnavailable:
            events.append({'type': 'TOOL_COMPLETED', 'tool': action.tool, 'status': 'error'})
            return {'status': 'error', 'error': 'search_unavailable', 'evidence': []}, 'search_unavailable'
        except Exception as exc:
            result = ToolResult(status='error', error=f'{type(exc).__name__}: {exc}')
        for item in result.evidence:
            evidence.append(item)
            self.store.save(self.run_id, item)
        events.append({'type': 'TOOL_COMPLETED', 'tool': action.tool, 'status': result.status})
        return result.model_dump(mode='json'), None
