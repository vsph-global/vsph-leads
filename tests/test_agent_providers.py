"""Provider adapter tests with mocked HTTP; no live calls (Phase 5)."""
import json

import pytest

from vsph_leads.agent_runtime.contracts import ActionProposal, ModelRequest, ModelResponse, ProviderError, RunLimits, ToolSpec
from vsph_leads.agent_runtime.providers import GeminiProvider, OpenAICompatProvider, build_provider

TOOL = ToolSpec(
    name='search_public', description='Search the web.',
    input_schema={
        'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query'],
        'additionalProperties': False,
    },
)


def request(step=1, messages=None, tools=None):
    return ModelRequest(
        model='m', step=step, tools=tools if tools is not None else [TOOL], limits=RunLimits(),
        messages=messages or [{'role': 'user', 'content': 'Find dentists'}],
    )


def test_openai_native_sends_tools_and_parses_tool_calls(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured.update(url=url, headers=headers, body=body)
        return {
            'id': 'call-1',
            'choices': [{'finish_reason': 'tool_calls', 'message': {
                'tool_calls': [{'id': 'x', 'type': 'function', 'function': {
                    'name': 'search_public', 'arguments': '{"query": "dentists mumbai"}',
                }}],
            }}],
            'usage': {'prompt_tokens': 10, 'completion_tokens': 5},
        }

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = OpenAICompatProvider('m', 'https://api.test/chat', 'secret')

    response = provider.complete(request())

    assert response.actions == [ActionProposal(tool='search_public', args={'query': 'dentists mumbai'})]
    assert response.usage == {'prompt_tokens': 10, 'completion_tokens': 5}
    assert captured['headers']['Authorization'] == 'Bearer secret'
    assert captured['body']['tools'][0]['function']['name'] == 'search_public'
    assert captured['body']['messages'][0] == {'role': 'user', 'content': 'Find dentists'}


def test_openai_native_converts_tool_roundtrip(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured['body'] = body
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"leads": []}'}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = OpenAICompatProvider('m', 'https://api.test/chat', 'secret')
    messages = [
        {'role': 'user', 'content': 'Find dentists'},
        {'role': 'assistant', 'actions': [{'id': 'call_1_0', 'tool': 'search_public', 'args': {'query': 'x'}}]},
        {'role': 'tool', 'tool': 'search_public', 'call_id': 'call_1_0', 'status': 'ok', 'data': {'n': 1}, 'evidence': [], 'error': None},
    ]

    response = provider.complete(request(messages=messages))

    assert response.final == {'leads': []}
    sent = captured['body']['messages']
    assert sent[1]['tool_calls'][0]['id'] == 'call_1_0'
    assert sent[2]['role'] == 'tool' and sent[2]['tool_call_id'] == 'call_1_0'


def test_openai_json_mode_parses_action_and_final(monkeypatch):
    responses = [
        {'choices': [{'message': {'content': '{"tool":"search_public","args":{"query":"dentists"}}'}}]},
        {'choices': [{'message': {'content': '```json\n{"final":{"leads":[{"name":"A"}]}}\n```'}}]},
    ]
    captured = []

    def fake_post(url, headers, body, timeout=60):
        captured.append(body)
        return responses.pop(0)

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = OpenAICompatProvider('m', 'https://api.test/chat', 'secret', mode='json')

    first = provider.complete(request())
    second = provider.complete(request())

    assert first.actions == [ActionProposal(tool='search_public', args={'query': 'dentists'})]
    assert second.final == {'leads': [{'name': 'A'}]}
    assert 'tools' not in captured[0]
    assert 'search_public' in captured[0]['messages'][0]['content']


def test_gemini_native_uses_header_and_function_declarations(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured.update(url=url, headers=headers, body=body)
        return {
            'responseId': 'r1',
            'candidates': [{'finishReason': 'STOP', 'content': {'parts': [
                {'functionCall': {'name': 'search_public', 'args': {'query': 'dentists'}}},
            ]}}],
        }

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = GeminiProvider('gemini-test', 'https://gemini.test/v1beta/models', 'secret')

    response = provider.complete(request())

    assert response.actions == [ActionProposal(tool='search_public', args={'query': 'dentists'})]
    assert 'key=' not in captured['url']
    assert captured['headers']['x-goog-api-key'] == 'secret'
    assert captured['body']['tools'][0]['functionDeclarations'][0]['name'] == 'search_public'
    params = captured['body']['tools'][0]['functionDeclarations'][0]['parameters']
    assert 'additionalProperties' not in params


def test_gemini_converts_tool_response(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured['body'] = body
        return {'candidates': [{'content': {'parts': [{'text': '{"leads": []}'}]}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = GeminiProvider('gemini-test', 'https://gemini.test/v1beta/models', 'secret')
    messages = [
        {'role': 'user', 'content': 'Find dentists'},
        {'role': 'assistant', 'actions': [{'id': 'call_1_0', 'tool': 'search_public', 'args': {'query': 'x'}}]},
        {'role': 'tool', 'tool': 'search_public', 'call_id': 'call_1_0', 'status': 'ok', 'data': {}, 'evidence': [], 'error': None},
    ]

    response = provider.complete(request(messages=messages))

    assert response.final == {'leads': []}
    sent = captured['body']['contents']
    assert sent[1]['parts'][0]['functionCall']['name'] == 'search_public'
    assert sent[2]['parts'][0]['functionResponse']['name'] == 'search_public'


def test_gemini_roundtrips_thought_signature():
    provider = GeminiProvider('gemini-test', 'https://gemini.test/v1beta/models', 'secret')
    action = ActionProposal(tool='search_public', args={'query': 'x'}, provider_meta={'thoughtSignature': 'sig'})
    contents = provider._contents(ModelRequest(
        model='m', step=2, tools=[TOOL], limits=RunLimits(),
        messages=[
            {'role': 'user', 'content': 'Find dentists'},
            {'role': 'assistant', 'actions': [{'id': 'call_1_0', **action.model_dump()}]},
            {'role': 'tool', 'tool': 'search_public', 'call_id': 'call_1_0', 'status': 'ok', 'data': {}, 'evidence': [], 'error': None},
        ],
    ))
    assert contents[1]['parts'][0]['thoughtSignature'] == 'sig'


def test_provider_http_error_becomes_provider_error(monkeypatch):
    import urllib.error
    import io

    def fake_urlopen(req, timeout=60):
        raise urllib.error.HTTPError(
            req.full_url, 429, 'Too Many Requests', {},
            io.BytesIO(json.dumps({'error': {'message': 'rate limited'}}).encode()),
        )

    from types import SimpleNamespace
    monkeypatch.setattr('urllib.request.build_opener', lambda *a: SimpleNamespace(open=fake_urlopen))
    provider = OpenAICompatProvider('m', 'https://api.test/chat', 'secret')

    with pytest.raises(ProviderError, match='HTTP 429'):
        provider.complete(request())


def test_build_provider_requires_key_and_uses_configured_model():
    with pytest.raises(ValueError, match='missing GROQ_API_KEY'):
        build_provider('groq', env={})
    provider = build_provider('groq', env={'GROQ_API_KEY': 'k'})
    assert provider.model == 'openai/gpt-oss-20b'
    gemini = build_provider('gemini', env={'GEMINI_API_KEY': 'k'}, mode='json')
    assert isinstance(gemini, GeminiProvider)
    with pytest.raises(ValueError, match='placeholder'):
        build_provider('openrouter', env={'OPEN_ROUTER_API_KEY': 'your-openrouter-key-here'})
    with pytest.raises(ValueError):
        build_provider('nope', env={})


def test_nvidia_gets_larger_output_budget(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured['body'] = body
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"leads": []}'}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = build_provider('nvidia', env={'NVIDIA_API_KEY': 'k'})
    provider.complete(request())
    assert captured['body']['max_tokens'] == 8192


def test_freeai_gets_larger_output_budget(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured['body'], captured['timeout'] = body, timeout
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"leads": []}'}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = build_provider('freeai', env={'FREEAI_API_KEY': 'k'})
    provider.complete(request())
    assert captured['body']['max_tokens'] == 8192
    assert captured['timeout'] == 240


def test_openrouter_uses_working_free_model_with_larger_budget(monkeypatch):
    captured = {}

    def fake_post(url, headers, body, timeout=60):
        captured['body'] = body
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"leads": []}'}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = build_provider('openrouter', env={'OPEN_ROUTER_API_KEY': 'sk-or-v1-test'})
    provider.complete(request())
    assert provider.model == 'nvidia/nemotron-3.5-lightning:free'
    assert captured['body']['max_tokens'] == 8192


def test_gemini_malformed_function_call_raises(monkeypatch):
    def fake_post(url, headers, body, timeout=60):
        return {'candidates': [{'finishReason': 'MALFORMED_FUNCTION_CALL', 'content': {'parts': [{'text': ''}]}}]}

    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', fake_post)
    provider = GeminiProvider('gemini-test', 'https://gemini.test/v1beta/models', 'secret')
    with pytest.raises(ProviderError, match='MALFORMED_FUNCTION_CALL'):
        provider.complete(request())

@pytest.mark.parametrize(('adapter','payload'), [
    ('openai', {'choices':[{'message':'invalid secret diagnostic'}]}),
    ('openai', {'choices':[{'message':{'tool_calls':['invalid secret diagnostic']}}]}),
    ('openai', {'choices':[{'message':{'content':{'secret':'diagnostic'}}}]}),
    ('gemini', {'candidates':[{'content':{'parts':['invalid secret diagnostic']}}]}),
])
def test_malformed_provider_shapes_report_bounded_error(adapter, payload, monkeypatch):
    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', lambda *a, **k:payload)
    provider = build_provider(adapter, {'OPENAI_API_KEY':'fixture', 'GEMINI_API_KEY':'fixture'})
    with pytest.raises(ProviderError, match='malformed') as error:
        provider.complete(request())
    assert 'secret' not in str(error.value)


def test_provider_usage_ignores_nonfinite_external_numbers(monkeypatch):
    data = {'choices':[{'message':{'content':'{"leads":[]}'}}], 'usage':{'completion_tokens':5,'bad':float('nan'),'overflow':float('inf')}}
    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json',lambda *a, **k:data)
    assert build_provider('openai', {'OPENAI_API_KEY':'fixture'}).complete(request()).usage == {'completion_tokens':5}
