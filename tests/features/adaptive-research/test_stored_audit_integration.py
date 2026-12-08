"""Integration through the accepted local audit service; no network or credentials."""
import json

import pytest

from vsph_leads.adaptive_research.effects import execute_reserved
from vsph_leads.adaptive_research.evidence import scope_for_audit
from vsph_leads.adaptive_research.steps import State, baseline, reserve
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService, FIXTURE_COMPANY
from test_effects import ReplayTransport


@pytest.mark.parametrize('provider', ['openai', 'ollama'])
def test_investigate_existing_synthetic_audit(tmp_path, provider):
    db = tmp_path / 'adaptive.db'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        seed = json.loads((ROOT / 'tests/contracts/seed.json').read_text())
        company = discovery.import_seed(Seed.model_validate(seed)).business
        assert company.id == FIXTURE_COMPANY
        audit = AuditService(engine, discovery)
        result = audit.run(company.id, AuditRequest(request_id='adaptive-fixture', confirmed=True, fixture='broken'))
        scope = scope_for_audit(audit, company.id, result.id)
        state = State('job-1', company.id, provider, 'fixture-model', 2, 1, scope)
        ids = list(baseline(state))
        assert ids, 'Broken fixture must provide measured findings'
        args = {'schema_version': 1, 'company_id': company.id, 'evidence_ids': ids}
        final = {**args, 'kind': 'assessment'}
        if provider == 'openai':
            responses = [
                {'status': 'completed', 'output': [{'type': 'function_call', 'name': 'lookup_evidence',
                                                   'call_id': 'call-1', 'arguments': json.dumps(args)}],
                 'usage': {'input_tokens': 20, 'output_tokens': 10}},
                {'status': 'completed', 'output': [{'type': 'message', 'content': [
                    {'type': 'output_text', 'text': json.dumps(final)}]}],
                 'usage': {'input_tokens': 30, 'output_tokens': 10}},
            ]
        else:
            responses = [
                {'done': True, 'done_reason': 'stop', 'message': {'content': '', 'tool_calls': [
                    {'function': {'name': 'lookup_evidence', 'arguments': args}}]},
                 'prompt_eval_count': 20, 'eval_count': 10},
                {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(final)},
                 'prompt_eval_count': 30, 'eval_count': 10},
            ]
        transport = ReplayTransport(responses)
        for _ in range(3):
            state = execute_reserved(reserve(state), transport, audit)
        assert state.reason == 'assessment'
        assert state.findings == tuple(ids)
        assert state.model.confirmed == 2 and state.model.input_tokens == 50
        assert state.tool.confirmed == 1 and state.model.ambiguous == 0
        assert len(transport.calls) == 2
        assert audit.history(company.id).total == 1  # Investigation only read stored evidence.
    finally:
        engine.dispose()
