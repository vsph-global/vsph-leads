"""Native provider contracts. No tool execution, fallback, or business prompts."""
from dataclasses import dataclass
import json
import re
from typing import Literal, Protocol

Provider = Literal['openai', 'ollama', 'groq', 'gemini', 'nvidia', 'openrouter', 'freeai', 'kilo']
CLOUD_PROVIDERS = ('openai', 'groq', 'gemini', 'nvidia', 'openrouter', 'freeai', 'kilo')
MODEL_LIST_PATHS = {
    'openai': '/v1/models', 'groq': '/openai/v1/models', 'gemini': '/v1beta/models?pageSize=1000',
    'nvidia': '/v1/models', 'openrouter': '/api/v1/models', 'ollama': '/api/tags',
}
Evidence = Literal['mocked', 'actual']
Status = Literal['supported', 'unsupported', 'unknown', 'unavailable']
ErrorCode = Literal['credential_unavailable', 'credential_store_unavailable', 'local_policy',
                    'authentication_failed', 'permission_denied', 'model_not_found', 'invalid_model_id',
                    'unsupported_operation', 'timeout', 'rate_limited', 'service_unavailable',
                    'malformed_response', 'request_rejected', 'execution_denied', 'provider_error']
ENDPOINT = 'http://127.0.0.1:11434'
MODEL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}\Z')

# OpenRouter represents floating aliases as ~organization/model[:variant].
# A leading tilde is not part of the ID syntax for other providers.
_OPENROUTER_ALIAS = re.compile(r'~[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:-]*\Z')


def valid_model_id(provider: str, value: object) -> bool:
    if not isinstance(value, str) or len(value) > 200 or '://' in value or '..' in value:
        return False
    return bool(MODEL_ID.fullmatch(value) or
                (provider == 'openrouter' and _OPENROUTER_ALIAS.fullmatch(value)))


class ProviderFailure(Exception):
    def __init__(self, code: ErrorCode):
        self.code = code
        super().__init__(code)


def validate_endpoint(endpoint: str) -> str:
    if endpoint != ENDPOINT:
        raise ProviderFailure('local_policy')
    return endpoint


class Transport(Protocol):
    evidence: Evidence

    def request(self, provider: Provider, method: str, path: str, *, key: str | None = None,
                body: dict | None = None) -> dict: ...


@dataclass(frozen=True)
class Model:
    model_id: str
    locality: Literal['external', 'reported_local', 'remote', 'unknown']


@dataclass(frozen=True)
class Capability:
    status: Status = 'unknown'
    basis: Literal['reported', 'tested', 'none'] = 'none'
    evidence: Evidence | None = None
    error: ErrorCode | None = None


@dataclass(frozen=True)
class Preflight:
    model_id: str
    structured_output: Capability
    tool_calling: Capability
    vision: Capability
    context_tokens: int | None
    context_evidence: Evidence | None


def _record(value: object) -> dict:
    if not isinstance(value, dict):
        raise ProviderFailure('malformed_response')
    return value


def _list(value: object, maximum: int = 5000) -> list:
    if not isinstance(value, list) or len(value) > maximum:
        raise ProviderFailure('malformed_response')
    return value


def _remote(row: dict, model_id: str) -> bool:
    return bool(row.get('remote_host') or row.get('remote_model') or
                'cloud' in re.split(r'[:/._-]', model_id.lower()))


def _locality(row: dict, model_id: str) -> Literal['reported_local', 'remote', 'unknown']:
    if _remote(row, model_id):
        return 'remote'
    digest = row.get('digest')
    size = row.get('size')
    details = row.get('details')
    if (isinstance(digest, str) and re.fullmatch(r'[a-fA-F0-9]{64}', digest)
            and type(size) is int and size > 0 and isinstance(details, dict)
            and details.get('format') == 'gguf'):
        return 'reported_local'
    return 'unknown'


def _schema() -> dict:
    return {'type': 'object', 'properties': {'ok': {'type': 'boolean'}},
            'required': ['ok'], 'additionalProperties': False}


def _ok(value: object) -> bool:
    if isinstance(value, str):
        if len(value) > 4096:
            return False
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return False
    return isinstance(value, dict) and set(value) == {'ok'} and value['ok'] is True


class Adapter:
    def __init__(self, provider: Provider, transport: Transport, *, key: str | None = None,
                 endpoint: str = ENDPOINT):
        if provider not in (*CLOUD_PROVIDERS, 'ollama'):
            raise ProviderFailure('request_rejected')
        if provider == 'ollama':
            validate_endpoint(endpoint)
        self.provider = provider
        self.transport = transport
        self._key = key if provider != 'ollama' else None
        self.models: tuple[Model, ...] = ()

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        if self.provider != 'ollama' and not self._key:
            raise ProviderFailure('credential_unavailable')
        return _record(self.transport.request(self.provider, method, path, key=self._key, body=body))

    def discover(self) -> tuple[Model, ...]:
        self.models = ()
        cloud = self.provider != 'ollama'
        path = MODEL_LIST_PATHS.get(self.provider)
        if not path:
            raise ProviderFailure('unsupported_operation')
        data = self._request('GET', path)
        rows = _list(data.get('data' if cloud and self.provider != 'gemini' else 'models'))
        models: list[Model] = []
        seen: set[str] = set()
        for raw in rows:
            row = _record(raw)
            if self.provider == 'gemini':
                # Model List API names have a "models/" prefix; only
                # generateContent models are usable for this workspace.
                methods = row.get('supportedGenerationMethods', [])
                if not isinstance(methods, list) or 'generateContent' not in methods:
                    continue
                name = row.get('name')
                model_id = name.removeprefix('models/') if isinstance(name, str) else None
            else:
                model_id = row.get('id' if cloud else 'model')
            if (not valid_model_id(self.provider, model_id)
                    or (self._key and self._key in model_id)
                    or model_id in seen):
                raise ProviderFailure('malformed_response')
            seen.add(model_id)
            models.append(Model(model_id, 'external' if cloud else _locality(row, model_id)))
        self.models = tuple(models)
        return self.models

    def probe(self, model_id: str) -> Preflight:
        model = next((m for m in self.models if m.model_id == model_id), None)
        if model is None:
            raise ProviderFailure('model_not_found')
        if self.provider == 'ollama' and model.locality != 'reported_local':
            raise ProviderFailure('local_policy')
        # An operator-requested connection check may make bounded model calls.
        # Actual transports without explicit inference support still fail closed.
        if self.transport.evidence != 'mocked' and not getattr(self.transport, 'allow_inference', False):
            raise ProviderFailure('execution_denied')
        vision, context = Capability(), None
        if self.provider == 'ollama':
            info = self._request('POST', '/api/show', {'model': model_id})
            if _remote(info, model_id):
                raise ProviderFailure('local_policy')
            caps = info.get('capabilities')
            if isinstance(caps, list) and all(isinstance(c, str) for c in caps):
                vision = Capability('supported' if 'vision' in caps else 'unsupported',
                                    'reported', self.transport.evidence)
            meta = info.get('model_info')
            if isinstance(meta, dict):
                arch = meta.get('general.architecture')
                size = meta.get(f'{arch}.context_length') if isinstance(arch, str) else None
                if type(size) is int and size > 0:
                    context = size
        structured = self._test(model_id, False)
        tools = self._test(model_id, True)
        return Preflight(model_id, structured, tools, vision, context,
                         self.transport.evidence if context is not None else None)

    def _test(self, model: str, tool: bool) -> Capability:
        schema = _schema()
        prompt = 'Call check with ok true.' if tool else 'Return a JSON object with ok true.'
        try:
            if self.provider == 'openai':
                body: dict = {'model': model, 'input': prompt, 'max_output_tokens': 128, 'store': False}
                if tool:
                    body.update(tools=[{'type': 'function', 'name': 'check', 'description': 'Synthetic check',
                                        'parameters': schema, 'strict': True}],
                                tool_choice={'type': 'function', 'name': 'check'}, parallel_tool_calls=False)
                else:
                    body['text'] = {'format': {'type': 'json_schema', 'name': 'check', 'schema': schema, 'strict': True}}
                result = self._request('POST', '/v1/responses', body)
                valid = self._openai_result(result, tool)
            else:
                body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'stream': False,
                        'options': {'num_predict': 128, 'num_ctx': 2048}, 'keep_alive': 0}
                if tool:
                    body['tools'] = [{'type': 'function', 'function': {'name': 'check',
                                     'description': 'Synthetic check', 'parameters': schema}}]
                else:
                    body['format'] = schema
                result = self._request('POST', '/api/chat', body)
                valid = self._ollama_result(result, tool)
            return Capability('supported' if valid else 'unknown', 'tested', self.transport.evidence)
        except ProviderFailure as exc:
            if exc.code in ('authentication_failed', 'permission_denied', 'rate_limited', 'timeout',
                            'service_unavailable', 'local_policy', 'execution_denied', 'model_not_found'):
                raise
            return Capability('unsupported' if exc.code == 'unsupported_operation' else 'unavailable',
                              'tested', self.transport.evidence, exc.code)

    @staticmethod
    def _openai_result(data: dict, tool: bool) -> bool:
        if data.get('status') != 'completed':
            return False
        items = [_record(x) for x in _list(data.get('output'), 64)]
        if tool:
            calls = [x for x in items if x.get('type') == 'function_call']
            return len(calls) == 1 and calls[0].get('name') == 'check' and _ok(calls[0].get('arguments'))
        texts = [_record(x) for item in items if item.get('type') == 'message'
                 for x in _list(item.get('content'), 64)]
        return len(texts) == 1 and texts[0].get('type') == 'output_text' and _ok(texts[0].get('text'))

    @staticmethod
    def _ollama_result(data: dict, tool: bool) -> bool:
        if data.get('done') is not True:
            return False
        message = _record(data.get('message'))
        if tool:
            calls = _list(message.get('tool_calls', []), 64)
            if len(calls) != 1:
                return False
            function = _record(_record(calls[0]).get('function'))
            return function.get('name') == 'check' and _ok(function.get('arguments'))
        return _ok(message.get('content')) and not message.get('tool_calls')
