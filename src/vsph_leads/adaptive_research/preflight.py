"""Explicit, local-only native mock capability preflight using TCT-010 Adapter."""
from ..provider_settings.adapters import Adapter, Preflight, Provider, ProviderFailure

# A fixed sentinel for the mock-only adapter's OpenAI key presence contract.
# Never read credentials or pass the sentinel to any real transport.
_SENTINEL = 'mock-preflight-no-secret'


class PreflightReplay:
    evidence = 'mocked'

    def request(self, provider, method, path, *, key=None, body=None):
        model = f'fixture-{provider}-v1'
        if provider == 'openai' and key == _SENTINEL:
            if (method, path) == ('GET', '/v1/models'):
                return {'data': [{'id': model}]}
            if (method, path) == ('POST', '/v1/responses') and body.get('model') == model:
                item = ({'type': 'function_call', 'name': 'check', 'arguments': '{"ok":true}'} if body.get('tools')
                        else {'type': 'message', 'content': [{'type':'output_text','text':'{"ok":true}'}]})
                return {'status': 'completed', 'output': [item]}
        if provider == 'ollama' and key is None:
            if (method, path) == ('GET', '/api/tags'):
                return {'models': [{'model': model, 'digest': 'a' * 64, 'size': 1, 'details': {'format':'gguf'}}]}
            if (method, path) == ('POST', '/api/show') and body.get('model') == model:
                return {'capabilities': ['completion','tools'], 'model_info': {'general.architecture':'fixture','fixture.context_length':4096}}
            if (method, path) == ('POST', '/api/chat') and body.get('model') == model:
                message = ({'tool_calls': [{'function': {'name':'check','arguments':{'ok':True}}}]}
                           if body.get('tools') else {'content':'{"ok":true}'})
                return {'done': True, 'message': message}
        raise ProviderFailure('execution_denied')


def eligible(snapshot: Preflight, provider: Provider, model_id: str) -> bool:
    return (provider in ('openai','ollama') and model_id == f'fixture-{provider}-v1'
            and snapshot.model_id == model_id
            and all(cap.status == 'supported' and cap.basis == 'tested' and cap.evidence == 'mocked'
                    for cap in (snapshot.structured_output, snapshot.tool_calling)))


def mock_preflight(provider: Provider) -> Preflight:
    model_id = f'fixture-{provider}-v1'
    adapter = Adapter(provider, PreflightReplay(), key=_SENTINEL if provider == 'openai' else None)
    adapter.discover()
    result = adapter.probe(model_id)
    if not eligible(result, provider, model_id):
        raise ProviderFailure('unsupported_operation')
    return result
