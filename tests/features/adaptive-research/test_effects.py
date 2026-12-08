import pytest

from vsph_leads.adaptive_research.effects import execute_reserved
from vsph_leads.adaptive_research.steps import reserve
from test_adaptive_decisions import wire
from test_requests_evidence import FakeAudit
from test_steps import start


class ReplayTransport:
    evidence = 'mocked'

    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, provider, method, path, *, key=None, body=None):
        assert method == 'POST' and key is None
        assert path == ('/v1/responses' if provider == 'openai' else '/api/chat')
        self.calls.append((provider, path, body))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.mark.parametrize('provider', ['openai', 'ollama'])
def test_reserved_effects_to_assessment(provider):
    transport = ReplayTransport([wire(provider, True), wire(provider)])
    audit = FakeAudit()
    state = start(provider)
    with pytest.raises(ValueError):
        execute_reserved(state, transport, audit)
    for _ in range(3):
        state = execute_reserved(reserve(state), transport, audit)
    assert state.phase == 'stopped' and state.reason == 'assessment'
    assert state.findings == ('e-1',) and len(transport.calls) == 2 and len(audit.reads) == 1
    with pytest.raises(ValueError):
        execute_reserved(state, transport, audit)


def test_live_transport_denied_before_request():
    transport = ReplayTransport([])
    transport.evidence = 'actual'
    state = execute_reserved(reserve(start()), transport, FakeAudit())
    assert state.reason == 'live_inference_denied' and not transport.calls


def test_provider_failure_stops_without_fallback():
    transport = ReplayTransport([TimeoutError('sensitive response')])
    state = execute_reserved(reserve(start()), transport, FakeAudit())
    assert state.reason == 'provider_failure' and state.model.ambiguous == 1
    assert len(transport.calls) == 1 and state.provider == 'openai'


def test_evidence_failure_stops():
    transport = ReplayTransport([wire('openai', True)])
    audit = FakeAudit()
    state = execute_reserved(reserve(start()), transport, audit)
    audit.observation = None
    state = execute_reserved(reserve(state), transport, audit)
    assert state.reason == 'evidence_unavailable' and state.tool.ambiguous == 1
    assert len(transport.calls) == 1 and not state.findings
