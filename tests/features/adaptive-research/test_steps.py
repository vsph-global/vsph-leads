from dataclasses import replace

import pytest

from vsph_leads.adaptive_research.steps import Evidence, State, baseline, model_result, reserve, stop, tool_result
from test_adaptive_decisions import wire

E = Evidence('company-1', 'audit-1', 'e-1', 'finding', 'measured_fixture')


def start(provider='openai', **kwargs):
    return replace(State('job-1', 'company-1', provider, 'fixture-model', 8, 12, (E,)), **kwargs)


def decide(state, response):
    pending = reserve(state)
    return model_result(pending, pending.action_id, response)


def lookup(state):
    pending = reserve(decide(state, wire(state.provider, True)))
    return tool_result(pending, pending.action_id, (E,))


@pytest.mark.parametrize('provider', ['openai', 'ollama'])
def test_adaptive_trace(provider):
    state = lookup(start(provider))
    assert state.observed == ('e-1',)
    state = decide(state, wire(provider))
    assert state.reason == 'assessment' and state.findings == baseline(state) == ('e-1',)
    assert (state.model.attempted, state.model.ambiguous, state.tool.confirmed) == (2, 2, 1)


def test_known_usage():
    response = wire('openai', True)
    response['usage'] = {'input_tokens': 10, 'output_tokens': 5}
    assert decide(start(), response).model.confirmed == 1


def test_limits_and_repeat():
    assert reserve(start(model_limit=0)).reason == 'model_limit'
    assert reserve(decide(start(tool_limit=0), wire('openai', True))).reason == 'tool_limit'
    state = lookup(lookup(lookup(start())))
    assert state.reason == 'no_progress' and state.tool.attempted == 3


def test_repair_bounded_and_no_policy_retry():
    state = start(repair_limit=1)
    state = decide(state, {})
    assert state.repairs == 1
    assert decide(state, {}).reason == 'invalid_model_output'
    assert decide(start(), wire('openai')).reason == 'policy_denied'


def test_ambiguous_recovery_and_stale_result():
    pending = reserve(start())
    stopped = stop(pending, 'interrupted')
    assert stopped.model.ambiguous == 1
    assert stop(stopped, 'cancelled') == stopped
    with pytest.raises(ValueError):
        model_result(stopped, pending.action_id, wire('openai', True))
    with pytest.raises(ValueError):
        model_result(pending, 'other', wire('openai', True))
    with pytest.raises(ValueError):
        reserve(pending)


def test_tool_scope_and_cancel():
    pending = reserve(decide(start(), wire('openai', True)))
    assert stop(pending, 'cancelled').tool.ambiguous == 1
    assert tool_result(pending, pending.action_id, (replace(E, company_id='other'),)).reason == 'evidence_mismatch'
    with pytest.raises(ValueError):
        start(scope=(replace(E, company_id='other'),))


def test_unmeasured_is_never_a_finding():
    evidence = replace(E, coverage='unmeasured')
    pending = reserve(decide(start(scope=(evidence,)), wire('openai', True)))
    state = tool_result(pending, pending.action_id, (evidence,))
    assert baseline(state) == ()
    assert decide(state, wire('openai')).reason == 'policy_denied'


def test_unknown_tool_is_denied_without_repair():
    response = wire('openai', True)
    response['output'][0]['name'] = 'shell'
    result = decide(start(), response)
    assert result.reason == 'policy_denied' and result.repairs == 0


def test_usage_tokens_and_limits():
    response = wire('ollama', True)
    response.update(prompt_eval_count=10, eval_count=3)
    result = decide(start('ollama'), response)
    assert (result.model.confirmed, result.model.input_tokens, result.model.output_tokens) == (1, 10, 3)
    assert reserve(lookup(start(model_limit=1))).reason == 'model_limit'


def test_native_tool_required():
    import json
    from test_adaptive_decisions import ARGS
    response = wire('ollama')
    response['message']['content'] = json.dumps({**ARGS, 'kind': 'tool', 'tool': 'lookup_evidence'})
    assert decide(start('ollama', repair_limit=0), response).reason == 'invalid_model_output'
