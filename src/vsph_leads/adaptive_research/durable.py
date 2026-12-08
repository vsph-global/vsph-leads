"""Adaptive handler driven by the existing durable worker, with no live inference."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json

from ..durable_run.contracts import AdaptiveCheckpoint, AdaptiveJobResult, AdaptiveRunConfig, BaselineComparison, BudgetUsage
from ..durable_run.store import AdaptiveCancelled, LeasedJob, RunStore
from ..http_audit.service import AuditService
from .effects import execute_reserved
from .preflight import eligible
from .steps import State, baseline, reserve, stop


class FixtureTransport:
    """Deterministic mock of native responses; NOT a model-quality experiment."""
    evidence = 'mocked'

    def request(self, provider, method, path, *, key=None, body=None):
        if key is not None or method != 'POST' or provider not in ('openai', 'ollama'):
            raise ValueError('Mock request denied')
        if path != ('/v1/responses' if provider == 'openai' else '/api/chat'):
            raise ValueError('Mock route denied')
        messages = body['input' if provider == 'openai' else 'messages']
        context = json.loads(messages[1]['content'])
        catalog = context['evidence_catalog']
        args = {'schema_version': 1, 'company_id': context['company_id']}
        lookup = [e['evidence_id'] for e in catalog if 'status' not in e]
        findings = [e['evidence_id'] for e in catalog
                    if e.get('status') == 'finding' and e.get('coverage') == 'measured_fixture']
        if lookup:
            args['evidence_ids'] = lookup
        elif findings:
            args.update(kind='assessment', evidence_ids=findings)
        else:
            args.update(kind='inconclusive', reason='insufficient_evidence')
        if provider == 'openai':
            output = ([{'type': 'function_call', 'name': 'lookup_evidence', 'call_id': 'fixture-call',
                        'arguments': json.dumps(args)}] if lookup else
                      [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps(args)}]}])
            return {'status': 'completed', 'output': output, 'usage': {'input_tokens': 0, 'output_tokens': 0}}
        message = ({'content': '', 'tool_calls': [{'function': {'name': 'lookup_evidence',
                    'arguments': args}}]} if lookup else {'content': json.dumps(args)})
        return {'done': True, 'done_reason': 'stop', 'message': message, 'prompt_eval_count': 0, 'eval_count': 0}


def _usage(state: State) -> BudgetUsage:
    return BudgetUsage(model_decisions=state.model.attempted, tool_calls=state.tool.attempted, http_requests=0)


def _validate(state: State, config: AdaptiveRunConfig, leased: LeasedJob) -> None:
    if (state.job_id != leased.job_id or state.company_id != leased.company_id
            or state.company_id != config.company_id or state.provider != config.provider
            or state.model_id != config.model_id or state.scope != config.scope
            or state.model_limit != config.limits.model_decisions or state.tool_limit != config.limits.tool_calls
            or not eligible(config.preflight, config.provider, config.model_id) or config.limits.http_requests != 0
            or any(e.audit_id != config.audit_id for e in state.scope)
            or state.repair_limit != 2 or not 0 <= state.repairs <= state.repair_limit
            or not 0 <= state.no_progress <= 2):
        raise ValueError('Adaptive checkpoint does not match frozen config')
    ids = {e.evidence_id for e in state.scope}
    for group in (state.observed, state.pending, state.findings):
        if len(group) != len(set(group)) or not set(group) <= ids:
            raise ValueError('Invalid adaptive evidence references')
    if not set(state.findings) <= set(baseline(state)) & set(state.observed):
        raise ValueError('Invalid finding scope')
    if bool(state.pending) != (state.phase in ('tool_ready', 'tool_pending')):
        raise ValueError('Invalid pending tool')
    for usage, limit, pending in ((state.model, state.model_limit, state.phase == 'model_pending'),
                                 (state.tool, state.tool_limit, state.phase == 'tool_pending')):
        if (min(usage.attempted, usage.confirmed, usage.ambiguous, usage.input_tokens, usage.output_tokens) < 0
                or usage.attempted > limit or usage.attempted != usage.confirmed + usage.ambiguous + int(pending)):
            raise ValueError('Invalid reservation accounting')


def _result(state: State, config: AdaptiveRunConfig) -> AdaptiveJobResult:
    reason = state.reason or 'invalid_model_output'
    status = ('completed' if reason == 'assessment' else
              'error' if reason in ('policy_denied', 'invalid_model_output', 'evidence_mismatch',
                                    'evidence_unavailable', 'provider_failure', 'live_inference_denied', 'invalid_request')
              else 'partial')
    base = baseline(state)
    unknowns = tuple(sorted(e.evidence_id for e in state.scope if e.coverage != 'measured_fixture'))
    comparison = BaselineComparison(supported=base, omitted_by_model=tuple(sorted(set(base)-set(state.findings))),
                                    additional_by_model=tuple(sorted(set(state.findings)-set(base))), unmeasured=unknowns)
    return AdaptiveJobResult(adaptive_status=status, audit_id=config.audit_id, provider=state.provider,
        model_id=state.model_id, reason=reason, findings=state.findings, baseline_findings=base, comparison=comparison,
        observed=state.observed, unknowns=tuple(sorted(e.evidence_id for e in state.scope
            if e.coverage != 'measured_fixture')), unobserved=tuple(sorted(e.evidence_id for e in state.scope
            if e.evidence_id not in state.observed)), model_usage=state.model, tool_usage=state.tool)


def _cancel(state: State) -> State:
    return replace(stop(state, 'cancelled_by_user'), reason='cancelled_by_user', findings=())


class AdaptiveJobHandler:
    name = 'synthetic_adaptive_research_v1'

    def __init__(self, audit: AuditService):
        self.audit = audit
        self.transport = FixtureTransport()

    def execute(self, store: RunStore, leased: LeasedJob) -> None:
        run = store.get_run(leased.run_id)
        if run is None or not isinstance(run.config, AdaptiveRunConfig):
            raise ValueError('Foreign adaptive run')
        config = run.config
        checkpoint = run.job.checkpoint
        if checkpoint is not None and not isinstance(checkpoint, AdaptiveCheckpoint):
            raise ValueError('Foreign adaptive checkpoint')
        state = (checkpoint.adaptive_state if checkpoint else State(leased.job_id, config.company_id,
            config.provider, config.model_id, config.limits.model_decisions, config.limits.tool_calls, config.scope))
        _validate(state, config, leased)
        if run.budget != _usage(state):
            raise ValueError('Adaptive budget and checkpoint disagree')
        deadline = (run.started_at or run.created_at) + timedelta(minutes=5)

        def commit(next_state: State, events: list[tuple[str, dict]]) -> bool:
            nonlocal checkpoint, state
            _validate(next_state, config, leased)
            new = AdaptiveCheckpoint(adaptive_state=next_state)
            try:
                store.advance_adaptive(leased, checkpoint, new, _usage(next_state), events,
                    _result(next_state, config) if next_state.phase == 'stopped' else None)
            except AdaptiveCancelled:
                next_state = _cancel(next_state)
                new = AdaptiveCheckpoint(adaptive_state=next_state)
                store.advance_adaptive(leased, checkpoint, new, _usage(next_state), events, _result(next_state, config))
            checkpoint, state = new, next_state
            return state.phase == 'stopped'

        if run.status == 'cancelling':
            commit(_cancel(state), [])
            return
        # A persisted pending effect may have been dispatched. Never retry it blindly.
        if state.phase in ('model_pending', 'tool_pending'):
            commit(stop(state, 'interrupted_ambiguous'), [('MODEL_FAILED' if state.phase == 'model_pending'
                else 'TOOL_FAILED', {'reason': 'interrupted_ambiguous', 'action_id': state.action_id})])
            return
        while state.phase != 'stopped':
            current = store.get_run(leased.run_id)
            if current is None:
                return
            if current.status == 'cancelling':
                commit(_cancel(state), [])
                return
            if datetime.now(timezone.utc) >= deadline:
                commit(stop(state, 'deadline'), [])
                return
            pending = reserve(state)
            if pending.phase == 'stopped':
                commit(pending, [])
                return
            model = pending.phase == 'model_pending'
            action_id = pending.action_id
            if commit(pending, [('MODEL_REQUESTED' if model else 'TOOL_STARTED',
                                 {'action_id': action_id, 'handler': self.name})]):
                return
            try:
                store.adaptive_dispatch_guard(leased, checkpoint)
            except AdaptiveCancelled:
                commit(_cancel(state), [])
                return
            if datetime.now(timezone.utc) >= deadline:
                commit(stop(state, 'deadline'), [])
                return
            next_state = execute_reserved(state, self.transport, self.audit)
            if datetime.now(timezone.utc) >= deadline:
                next_state = replace(stop(next_state, 'deadline'), reason='deadline', findings=())
            failed = next_state.reason in ('provider_failure', 'invalid_request', 'live_inference_denied',
                'evidence_mismatch', 'evidence_unavailable', 'invalid_model_output', 'policy_denied')
            events = [('MODEL_FAILED' if failed else 'MODEL_COMPLETED', {'action_id': action_id,
                'reason': next_state.reason, 'phase': next_state.phase, 'provider_call_id': next_state.provider_call_id,
                'repair_attempts': next_state.repairs, 'model_confirmed': next_state.model.confirmed,
                'model_ambiguous': next_state.model.ambiguous})] if model else [
                ('TOOL_FAILED' if failed else 'TOOL_COMPLETED', {'action_id': action_id,
                    'reason': next_state.reason, 'observed': list(next_state.observed),
                    'provider_call_id': state.provider_call_id})]
            if next_state.reason == 'policy_denied':
                events.append(('ACTION_DENIED', {'action_id': action_id, 'reason': 'policy_denied'}))
            if commit(next_state, events):
                return
