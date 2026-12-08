import io
import json
from unittest.mock import patch

import pytest

from vsph_leads.provider_settings.adapters import ProviderFailure
from vsph_leads.provider_settings.native import NativeTransport, MAX_BYTES


class Response:
    def __init__(self, status, body, encoding='identity'):
        self.status = status
        self.body = io.BytesIO(body)
        self.encoding = encoding

    def getheader(self, name, default=None):
        return self.encoding if name == 'Content-Encoding' else default

    def read1(self, length):
        return self.body.read(length)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


@pytest.mark.parametrize('status,code', [(401,'authentication_failed'),(403,'permission_denied'),(429,'rate_limited'),(503,'service_unavailable'),(302,'request_rejected')])
def test_openai_error_is_normalized_and_never_redirected(status, code):
    with patch('http.client.HTTPSConnection') as connect:
        conn = connect.return_value
        conn.getresponse.return_value = Response(status, b'synthetic secret error')
        with pytest.raises(ProviderFailure, match='^'+code+'$'):
            NativeTransport(allow_metadata=True).request('openai','GET','/v1/models',key='synthetic-key')
        connect.assert_called_once_with('api.openai.com',443,timeout=8.0)
        conn.request.assert_called_once()
        assert conn.request.call_args.kwargs['headers']['Authorization'] == 'Bearer synthetic-key'
        conn.close.assert_called_once()


def test_local_fixed_host_and_no_authentication_or_proxy(monkeypatch):
    monkeypatch.setenv('HTTP_PROXY','http://proxy.invalid')
    with patch('http.client.HTTPConnection') as connect:
        conn = connect.return_value
        conn.getresponse.return_value = Response(200,json.dumps({'models':[]}).encode())
        assert NativeTransport(allow_metadata=True).request('ollama','GET','/api/tags') == {'models':[]}
        connect.assert_called_once_with('127.0.0.1',11434,timeout=8.0)
        assert 'Authorization' not in conn.request.call_args.kwargs['headers']
        conn.getresponse.return_value = Response(307,b'')
        with pytest.raises(ProviderFailure,match='local_policy'):
            NativeTransport(allow_metadata=True).request('ollama','GET','/api/tags')
        assert conn.request.call_count == 2


@pytest.mark.parametrize('body,encoding', [
    pytest.param(b'x'*(MAX_BYTES+1), 'identity', id='oversized-body'),
    pytest.param(b'bad JSON', 'identity', id='malformed-json'),
    pytest.param(b'{}', 'gzip', id='unsupported-encoding'),
    pytest.param(b'[]', 'identity', id='non-object-json'),
])
def test_response_bounds_and_type(body,encoding):
    with patch('http.client.HTTPConnection') as connect:
        connect.return_value.getresponse.return_value = Response(200,body,encoding)
        with pytest.raises(ProviderFailure, match='malformed_response'):
            NativeTransport(allow_metadata=True).request('ollama','GET','/api/tags')


def test_native_inference_and_unauthorized_metadata_cannot_connect():
    with patch('http.client.HTTPConnection') as local, patch('http.client.HTTPSConnection') as remote:
        for provider, method, path, allow in [('openai','GET','/v1/models',False),('openai','POST','/v1/responses',True),('ollama','POST','/api/chat',True),('ollama','GET','/api/tags',False)]:
            with pytest.raises(ProviderFailure, match='execution_denied'):
                NativeTransport(allow_metadata=allow).request(provider,method,path,key='synthetic-key')
        local.assert_not_called()
        remote.assert_not_called()


def test_timeout_is_safe():
    with patch('http.client.HTTPConnection') as connect:
        connect.return_value.request.side_effect = TimeoutError('sensitive detail')
        with pytest.raises(ProviderFailure, match='^timeout$'):
            NativeTransport(allow_metadata=True).request('ollama','GET','/api/tags')
