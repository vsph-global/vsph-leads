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
    provider_failure_reason,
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

    def save_many(self, run_id: str, evidence: list[Evidence]) -> None:
        if evidence:
            with self._db:
                self._db.executemany(
                    'INSERT OR REPLACE INTO evidence (id, run_id, data) VALUES (?, ?, ?)',
                    ((item.id, run_id, item.model_dump_json()) for item in evidence),
                )

    def save(self, run_id: str, evidence: Evidence) -> None:
        self.save_many(run_id, [evidence])

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> 'EvidenceStore':
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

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
        # The ordinary run already holds evidence in RunResult. Only duplicate
        # it to SQLite when the caller actually requests a durable store.
        self.store = store
        self.run_id = run_id or uuid4().hex

    def run(self, prompt: str, cancel: Callable[[], bool] | None = None) -> RunResult:
        messages: list[dict[str, Any]] = [{'role': 'user', 'content': prompt}]
        evidence: list[Evidence] = []
        events: list[dict[str, Any]] = []
        steps = tool_calls = no_progress = 0
        source_signatures: set[tuple[str,str,str,str]] = set()
        empty_searches = 0
        usable_searches = 0
        # Tool definitions are immutable within this run; don't regenerate the
        # expensive Pydantic schemas every provider turn.
        specs = [t.spec for t in self.tools.values()]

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
                model=self.model, messages=[*messages], tools=specs,
                step=step, limits=self.limits,
            )
            if cancel and cancel():
                return finish('cancelled', 'cancelled')
            try:
                response = self.provider.complete(request)
            except ProviderError as exc:
                if cancel and cancel():
                    return finish('cancelled', 'cancelled')
                reason = provider_failure_reason(exc)
                events.append({'type': 'MODEL_FAILED', 'step': step, 'error': reason})
                return finish('failed', reason)
            if cancel and cancel():
                return finish('cancelled', 'cancelled')
            events.append({'type': 'MODEL_COMPLETED', 'step': step, 'actions': [a.tool for a in response.actions]})
            if response.final is not None:
                if (empty_searches and not usable_searches and not evidence
                        and isinstance(response.final.get('leads'), list) and not response.final['leads']):
                    return finish('failed','search_no_results')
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
                observation, denied = self._execute(action, tool_calls, evidence, events, cancel)
                if denied == 'cancelled' or (cancel and cancel()):
                    return finish('cancelled', 'cancelled')
                if denied == 'tool_budget':
                    return finish('failed', 'tool_budget')
                if denied == 'search_unavailable':
                    return finish('failed', 'search_unavailable')
                if denied is None:
                    tool_calls += 1
                    # IDs and artifact IDs change on repeated calls. Count
                    # distinct observed source text rather than fresh UUIDs.
                    signatures = {(e.get('tool',''), e.get('source_url') or '',
                                   e.get('excerpt') or '', str(e.get('payload',{}).get('title') or ''))
                                  for e in observation['evidence'] if e.get('source_url')}
                    new_signatures = signatures-source_signatures
                    source_signatures.update(signatures)
                    if action.tool=='search_public' and observation['status']=='ok':
                        results = observation.get('data',{}).get('results')
                        if isinstance(results,list):
                            if observation['evidence']:
                                usable_searches += 1
                            elif not results:
                                empty_searches += 1
                    if new_signatures:
                        no_progress = 0
                    else:
                        no_progress += 1
                    if no_progress >= self.limits.max_no_progress:
                        reason = 'search_no_results' if empty_searches and not usable_searches and not evidence else 'no_progress'
                        return finish('failed', reason)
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
        cancel: Callable[[], bool] | None = None,
    ) -> tuple[dict[str, Any], str | None]:
        tool = self.tools.get(action.tool)
        if tool is None:
            events.append({'type': 'ACTION_DENIED', 'tool': action.tool, 'reason': 'unknown_tool'})
            return ToolResult(status='denied', error='unknown tool').model_dump(mode='json'), 'denied'
        try:
            args = tool.args_model.model_validate(action.args)
        except ValidationError:
            events.append({'type': 'ACTION_DENIED', 'tool': action.tool, 'reason': 'invalid_args'})
            return ToolResult(status='denied', error='invalid args: use the declared tool schema').model_dump(mode='json'), 'denied'
        if tool_calls >= self.limits.max_tool_calls:
            events.append({'type': 'TOOL_BUDGET_EXCEEDED', 'tool': action.tool})
            return ToolResult(status='denied', error='tool budget exceeded').model_dump(mode='json'), 'tool_budget'
        if cancel and cancel():
            return ToolResult(status='error', error='cancelled').model_dump(mode='json'), 'cancelled'
        try:
            result = tool.handler(args)
        except SearchBackendUnavailable:
            events.append({'type': 'TOOL_COMPLETED', 'tool': action.tool, 'status': 'error'})
            return ToolResult(status='error', error='search_unavailable').model_dump(mode='json'), 'search_unavailable'
        except Exception:
            # A tool exception may contain machine paths or internal secrets.
            # Its observation goes to the provider, so expose only a stable error.
            result = ToolResult(status='error', error='tool execution failed')
        if cancel and cancel():
            return ToolResult(status='error', error='cancelled').model_dump(mode='json'), 'cancelled'
        evidence.extend(result.evidence)
        if self.store is not None:
            self.store.save_many(self.run_id, result.evidence)
        events.append({'type': 'TOOL_COMPLETED', 'tool': action.tool, 'status': result.status})
        return result.model_dump(mode='json'), None
