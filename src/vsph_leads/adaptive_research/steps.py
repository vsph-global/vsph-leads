"""Pure adaptive job transitions. The durable worker owns persistence and dispatch.

No transport, database, worker, or retry scheduler is created here. Reserve states
must be fenced and durably committed before dispatch; results must be committed
atomically with usage and events. Only synthetic evidence is supported.
"""
from dataclasses import dataclass, replace
from typing import Literal

from .decisions import Assessment, Inconclusive, InvalidDecision, Lookup, PolicyDenied, Provider, authorize_lookup, normalize, validate_assessment

Status = Literal['pass', 'finding', 'unknown', 'blocked', 'error', 'not_applicable', 'not_run']


@dataclass(frozen=True)
class Evidence:
    company_id: str
    audit_id: str
    evidence_id: str
    status: Status
    coverage: Literal['measured_fixture', 'unmeasured']
    check_id: str = ''
    source_url: str = ''
    excerpt: str = ''
    limitation: str = ''
    captured_at: str = ''


@dataclass(frozen=True)
class Usage:
    attempted: int = 0
    confirmed: int = 0
    ambiguous: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    def reserve(self):
        if self.attempted != self.confirmed + self.ambiguous:
            raise ValueError('Outstanding reservation')
        return replace(self, attempted=self.attempted + 1)

    def settle(self, confirmed: bool, input_tokens: int = 0, output_tokens: int = 0):
        if self.attempted != self.confirmed + self.ambiguous + 1:
            raise ValueError('No outstanding reservation')
        return replace(self, confirmed=self.confirmed + int(confirmed), ambiguous=self.ambiguous + int(not confirmed),
                       input_tokens=self.input_tokens + input_tokens, output_tokens=self.output_tokens + output_tokens)


@dataclass(frozen=True)
class State:
    job_id: str
    company_id: str
    provider: Provider
    model_id: str
    model_limit: int
    tool_limit: int
    scope: tuple[Evidence, ...]
    repair_limit: int = 2
    phase: Literal['ready', 'model_pending', 'tool_ready', 'tool_pending', 'stopped'] = 'ready'
    model: Usage = Usage()
    tool: Usage = Usage()
    pending: tuple[str, ...] = ()
    observed: tuple[str, ...] = ()
    repairs: int = 0
    no_progress: int = 0
    findings: tuple[str, ...] = ()
    reason: str | None = None
    provider_call_id: str | None = None

    def __post_init__(self):
        if (self.provider not in ('openai', 'ollama') or not self.job_id or not self.company_id or not self.model_id
                or type(self.model_limit) is not int or type(self.tool_limit) is not int
                or not 0 <= self.model_limit <= 8 or not 0 <= self.tool_limit <= 12
                or type(self.repair_limit) is not int or not 0 <= self.repair_limit <= 2 or len(self.scope) > 32
                or any(e.company_id != self.company_id for e in self.scope)
                or len({e.evidence_id for e in self.scope}) != len(self.scope)):
            raise ValueError('Invalid synthetic research scope or limits')

    @property
    def action_id(self) -> str:
        if self.phase == 'model_pending':
            return f'{self.job_id}:model:{self.model.attempted}'
        if self.phase == 'tool_pending':
            return f'{self.job_id}:tool:{self.tool.attempted}'
        raise ValueError('No pending action')


def stop(state: State, reason: str) -> State:
    """Conservatively reconcile any outstanding intent; never redispatch it."""
    if state.phase == 'stopped':
        return state
    model = state.model.settle(False) if state.phase == 'model_pending' else state.model
    tool = state.tool.settle(False) if state.phase == 'tool_pending' else state.tool
    return replace(state, phase='stopped', reason=reason, model=model, tool=tool, pending=())


def reserve(state: State) -> State:
    if state.phase == 'ready':
        if state.model.attempted >= state.model_limit:
            return stop(state, 'model_limit')
        return replace(state, phase='model_pending', model=state.model.reserve())
    if state.phase == 'tool_ready':
        if state.tool.attempted >= state.tool_limit:
            return stop(state, 'tool_limit')
        return replace(state, phase='tool_pending', tool=state.tool.reserve())
    raise ValueError('Cannot reserve in this phase')


def baseline(state: State) -> tuple[str, ...]:
    """Deterministic comparator on the same frozen synthetic evidence scope."""
    return tuple(sorted(e.evidence_id for e in state.scope if e.status == 'finding' and e.coverage == 'measured_fixture'))


def _usage_tokens(provider: Provider, response: object) -> tuple[int, int] | None:
    if not isinstance(response, dict):
        return None
    usage = response.get('usage') if provider == 'openai' else response
    fields = ('input_tokens', 'output_tokens') if provider == 'openai' else ('prompt_eval_count', 'eval_count')
    if isinstance(usage, dict) and all(type(usage.get(k)) is int and 0 <= usage[k] <= 1000000 for k in fields):
        return usage[fields[0]], usage[fields[1]]
    return None


def model_result(state: State, action_id: str, response: object) -> State:
    if state.phase != 'model_pending' or action_id != state.action_id:
        raise ValueError('Stale or mismatched model result')
    tokens = _usage_tokens(state.provider, response)
    state = replace(state, phase='ready', model=state.model.settle(tokens is not None, *(tokens or (0, 0))))
    try:
        decision = normalize(state.provider, response)
        proposal = decision.proposal
        state = replace(state, provider_call_id=decision.call_id)
    except PolicyDenied:
        return stop(state, 'policy_denied')
    except InvalidDecision:
        if state.repairs >= state.repair_limit:
            return stop(state, 'invalid_model_output')
        return replace(state, repairs=state.repairs + 1)
    try:
        if proposal.company_id != state.company_id:
            raise InvalidDecision('Company mismatch')
        if isinstance(proposal, Lookup):
            ids = authorize_lookup(proposal, state.company_id, {e.evidence_id for e in state.scope})
            return replace(state, phase='tool_ready', pending=ids)
        if isinstance(proposal, Inconclusive):
            return stop(state, proposal.reason)
        if isinstance(proposal, Assessment):
            findings = validate_assessment(proposal, state.company_id, {eid: 'finding' for eid in baseline(state)}, set(state.observed))
            if not findings:
                return stop(state, 'insufficient_evidence')
            return replace(stop(state, 'assessment'), findings=tuple(sorted(findings)))
    except InvalidDecision:
        return stop(state, 'policy_denied')
    return stop(state, 'invalid_model_output')


def tool_result(state: State, action_id: str, observations: tuple[Evidence, ...]) -> State:
    if state.phase != 'tool_pending' or action_id != state.action_id:
        raise ValueError('Stale or mismatched tool result')
    expected = {e.evidence_id: e for e in state.scope if e.evidence_id in state.pending}
    state = replace(state, phase='ready', tool=state.tool.settle(True), pending=())
    if len(observations) != len(expected) or {e.evidence_id: e for e in observations} != expected:
        return stop(state, 'evidence_mismatch')
    seen = set(state.observed) | set(expected)
    progress = 0 if seen != set(state.observed) else state.no_progress + 1
    state = replace(state, observed=tuple(sorted(seen)), no_progress=progress)
    return stop(state, 'no_progress') if progress >= 2 else state
