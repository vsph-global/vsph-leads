"""Dedicated fixed-host metadata and explicit connection-test transport."""
import http.client
import json
from time import monotonic

from .adapters import Evidence, Provider, ProviderFailure, MODEL_LIST_PATHS

MAX_BYTES = 1024 * 1024
TIMEOUT = 8.0
ROUTES = {(provider, 'GET', path) for provider, path in MODEL_LIST_PATHS.items()} | {
    ('ollama', 'POST', '/api/show'),
}
INFERENCE_ROUTES = {('openai', 'POST', '/v1/responses'), ('ollama', 'POST', '/api/chat')}
HOSTS = {
    'openai':'api.openai.com', 'groq':'api.groq.com', 'gemini':'generativelanguage.googleapis.com',
    'nvidia':'integrate.api.nvidia.com', 'openrouter':'openrouter.ai',
}


class NativeTransport:
    evidence: Evidence = 'actual'

    def __init__(self, *, allow_metadata: bool = False, allow_inference: bool = False):
        self.allow_metadata = allow_metadata
        self.allow_inference = allow_inference

    def request(self, provider: Provider, method: str, path: str, *, key: str | None = None,
                body: dict | None = None) -> dict:
        if not ((self.allow_metadata and (provider, method, path) in ROUTES) or (self.allow_inference and (provider, method, path) in INFERENCE_ROUTES)):
            raise ProviderFailure('execution_denied')
        if provider != 'ollama' and not key:
            raise ProviderFailure('credential_unavailable')
        headers = {'Accept': 'application/json', 'Accept-Encoding': 'identity'}
        if provider != 'ollama':
            if provider == 'gemini':
                headers['x-goog-api-key'] = key
            else:
                headers['Authorization'] = 'Bearer ' + key
            connection = http.client.HTTPSConnection(HOSTS[provider], 443, timeout=TIMEOUT)
        else:
            connection = http.client.HTTPConnection('127.0.0.1', 11434, timeout=TIMEOUT)
        payload = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            payload = json.dumps(body).encode('utf-8')
            if len(payload) > 4096:
                raise ProviderFailure('request_rejected')
        deadline = monotonic() + TIMEOUT
        try:
            # http.client does not honor environment HTTP proxies or follow redirects.
            connection.request(method, path, body=payload, headers=headers)
            with connection.getresponse() as response:
                status = response.status
                if 300 <= status < 400:
                    raise ProviderFailure('local_policy' if provider == 'ollama' else 'request_rejected')
                if status != 200:
                    code = {400: 'request_rejected', 401: 'authentication_failed', 403: 'permission_denied',
                            404: 'model_not_found', 408: 'timeout', 429: 'rate_limited',
                            501: 'unsupported_operation', 503: 'service_unavailable'}.get(status, 'provider_error')
                    raise ProviderFailure(code)
                if response.getheader('Content-Encoding', 'identity').lower() != 'identity':
                    raise ProviderFailure('malformed_response')
                chunks = bytearray()
                while True:
                    if monotonic() >= deadline:
                        raise ProviderFailure('timeout')
                    chunk = response.read1(min(65536, MAX_BYTES + 1 - len(chunks)))
                    chunks.extend(chunk)
                    if len(chunks) > MAX_BYTES:
                        raise ProviderFailure('malformed_response')
                    if not chunk:
                        break
                if monotonic() >= deadline:
                    raise ProviderFailure('timeout')
                try:
                    data = json.loads(chunks)
                except (ValueError, RecursionError):
                    raise ProviderFailure('malformed_response') from None
                if not isinstance(data, dict):
                    raise ProviderFailure('malformed_response')
                return data
        except TimeoutError:
            raise ProviderFailure('timeout') from None
        except (OSError, http.client.HTTPException):
            raise ProviderFailure('service_unavailable') from None
        except (ValueError, UnicodeError):
            raise ProviderFailure('request_rejected') from None
        finally:
            connection.close()
