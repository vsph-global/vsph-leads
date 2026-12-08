from dataclasses import replace
from types import SimpleNamespace

import pytest

from vsph_leads.adaptive_research.evidence import read_pending, scope_for_audit
from vsph_leads.adaptive_research.requests import build_request
from vsph_leads.adaptive_research.steps import reserve, tool_result
from test_adaptive_decisions import wire
from test_steps import E, decide, start


@pytest.mark.parametrize('provider,path', [('openai', '/v1/responses'), ('ollama', '/api/chat')])
def test_native_request(provider, path):
    state = reserve(start(provider))
    req = build_request(state)
    assert req.path == path and req.action_id == state.action_id and req.evidence == 'mocked'
    messages = req.body['input' if provider == 'openai' else 'messages']
    assert 'finding' not in messages[1]['content']
    assert 'api_key' not in req.body
    assert req.body['tools'][0]['type'] == 'function'
    if provider == 'openai':
        assert req.body['store'] is False and req.body['parallel_tool_calls'] is False
    else:
        assert req.body['stream'] is False and req.body['keep_alive'] == 0
    with pytest.raises(ValueError):
        build_request(start(provider))


def test_request_denies_cloud_model():
    with pytest.raises(ValueError):
        build_request(reserve(start('ollama', model_id='model:cloud')))


class FakeAudit:
    def __init__(self):
        self.observation = E
        self.eligibility = 'supported_fixture'
        self.reads = []

    def history(self, company_id, limit, offset):
        assert (company_id, limit, offset) == ('company-1', 20, 0)
        return SimpleNamespace(eligibility=SimpleNamespace(status=self.eligibility),
                               items=[SimpleNamespace(id='audit-1', company_id=company_id,
                                                      observations=[self.observation])])

    def get_evidence(self, company_id, audit_id, evidence_id):
        self.reads.append((company_id, audit_id, evidence_id))
        return self.observation


def test_scoped_public_contract():
    audit = FakeAudit()
    scope = scope_for_audit(audit, 'company-1', 'audit-1')
    state = start(scope=scope)
    with pytest.raises(ValueError):
        read_pending(audit, state)
    pending = reserve(decide(state, wire('openai', True)))
    state = tool_result(pending, pending.action_id, read_pending(audit, pending))
    assert state.observed == ('e-1',)
    assert audit.reads == [('company-1', 'audit-1', 'e-1')]
    assert 'finding' in build_request(reserve(state)).body['input'][1]['content']
    audit.observation = replace(E, coverage='unmeasured')
    with pytest.raises(ValueError):
        read_pending(audit, pending)
    with pytest.raises(LookupError):
        scope_for_audit(audit, 'company-1', 'other')
    audit.eligibility = 'candidate_unverified'
    with pytest.raises(ValueError):
        scope_for_audit(audit, 'company-1', 'audit-1')
