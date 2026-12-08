import pytest

from vsph_leads.provider_settings.adapters import (
    Adapter, ProviderFailure, validate_endpoint,
)


class RecordedTransport:
    evidence = 'mocked'

    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, provider, method, path, *, key=None, body=None):
        self.calls.append((provider, method, path, key, body))
        return next(self.responses)


def test_openai_discovery_and_explicit_probe():
    transport = RecordedTransport(
        {'data': [{'id': 'synthetic-model', 'object': 'model'}]},
        {'status': 'completed', 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': '{"ok":true}'}]}]},
        {'status': 'completed', 'output': [{'type': 'function_call',
            'name': 'check', 'arguments': '{"ok":true}', 'call_id': 'synthetic'}]},
    )
    adapter = Adapter('openai', transport, key='sentinel-test-only')
    assert adapter.discover()[0].model_id == 'synthetic-model'
    assert transport.calls == [('openai', 'GET', '/v1/models', 'sentinel-test-only', None)]
    result = adapter.probe('synthetic-model')
    assert result.structured_output.status == result.tool_calling.status == 'supported'
    assert result.structured_output.evidence == 'mocked'
    assert result.context_tokens is None and result.vision.status == 'unknown'
    assert len(transport.calls) == 3
    assert all(c[2] == '/v1/responses' and c[4]['store'] is False for c in transport.calls[1:])
    assert transport.calls[1][4]['text']['format']['strict'] is True
    assert transport.calls[2][4]['tool_choice'] == {'type': 'function', 'name': 'check'}


def test_ollama_native_metadata_and_probe():
    transport = RecordedTransport(
        {'models': [{'model': 'synthetic:local', 'size': 100, 'digest': 'a'*64,
                     'details': {'format': 'gguf'}},
                    {'model': 'synthetic:cloud', 'remote_host': 'https://ollama.com'}]},
        {'capabilities': ['completion', 'tools'], 'model_info': {
            'general.architecture': 'synthetic', 'synthetic.context_length': 2048}},
        {'done': True, 'message': {'content': '{"ok":true}'}},
        {'done': True, 'message': {'tool_calls': [{'function': {'name': 'check', 'arguments': {'ok': True}}}]}},
    )
    adapter = Adapter('ollama', transport)
    models = adapter.discover()
    assert [m.locality for m in models] == ['reported_local', 'remote']
    result = adapter.probe('synthetic:local')
    assert result.context_tokens == 2048
    assert result.context_evidence == 'mocked'
    assert result.structured_output.status == result.tool_calling.status == 'supported'
    assert result.vision.status == 'unsupported' and result.vision.basis == 'reported'
    assert [c[2] for c in transport.calls] == ['/api/tags', '/api/show', '/api/chat', '/api/chat']
    assert all(c[3] is None for c in transport.calls)
    assert transport.calls[2][4]['stream'] is False
    assert transport.calls[2][4]['options']['num_predict'] == 128
    assert 'format' in transport.calls[2][4]
    assert transport.calls[3][4]['tools'][0]['function']['name'] == 'check'


@pytest.mark.parametrize('endpoint', ['https://127.0.0.1:11434', 'http://localhost:11434',
    'http://127.0.0.1:11434/', 'http://127.0.0.1:11434@evil.example',
    'http://192.168.1.1:11434', 'http://127.0.0.1:11434/api', 'http://127.0.0.1:11434?x=1'])
def test_reject_ambiguous_or_remote_endpoint(endpoint):
    with pytest.raises(ProviderFailure, match='local_policy'):
        validate_endpoint(endpoint)


def test_remote_and_unknown_model_cannot_probe():
    transport = RecordedTransport({'models': [{'model': 'remote', 'remote_model': 'x'}, {'model': 'unknown'}]})
    adapter = Adapter('ollama', transport)
    adapter.discover()
    for model in ('remote', 'unknown', 'missing'):
        with pytest.raises(ProviderFailure):
            adapter.probe(model)
    assert len(transport.calls) == 1


def test_missing_key_and_malformed_model_list():
    transport = RecordedTransport({'data': [{'id': 12}]})
    with pytest.raises(ProviderFailure, match='credential_unavailable'):
        Adapter('openai', transport).discover()
    assert not transport.calls
    with pytest.raises(ProviderFailure, match='malformed_response'):
        Adapter('openai', transport, key='sentinel').discover()


def test_probe_does_not_treat_wrong_schema_or_tool_as_success():
    transport = RecordedTransport({'data': [{'id': 'synthetic'}]},
        {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"ok":1}'}]}]},
        {'status': 'completed', 'output': [{'type': 'function_call', 'name': 'different', 'arguments': '{"ok":true}'}]})
    adapter = Adapter('openai', transport, key='sentinel')
    adapter.discover()
    result = adapter.probe('synthetic')
    assert result.structured_output.status == result.tool_calling.status == 'unknown'
