"""Exercise the registered API and CLI using synthetic-only provider responses."""
import json
import sys

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.cli import main
from vsph_leads.db import initialize
from vsph_leads.provider_settings.credentials import WindowsCredentialStore
from vsph_leads.provider_settings.service import service_for


def test_production_interfaces_and_security(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('VSPH_PROVIDER_METADATA_AUTHORIZED', raising=False)
    monkeypatch.setattr('vsph_leads.provider_settings.native.NativeTransport.request',
        lambda self, provider, method, path, **kwargs: {'data': [{'id':'fixture-model'}]})
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-integration-key')
    db = tmp_path / 'workspace.db'
    initialize(db)
    prefix = '/api/provider-settings'
    base = 'http://127.0.0.1:8765'
    with TestClient(create_app(db), base_url=base) as client:
        headers = {'Origin': base, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        assert client.get(prefix).json()['provider'] is None
        assert client.get(prefix, headers={'Host': 'evil.example'}).status_code == 403
        assert client.get(prefix, headers={'Origin': 'https://evil.example'}).status_code == 403
        assert client.put(prefix, json={'provider': 'ollama', 'endpoint': 'http://127.0.0.1:11434'}).status_code == 403
        response = client.put(prefix, json={'provider': 'openai', 'credential_source': 'environment'}, headers=headers)
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        assert response.json()['credential_status'] == 'present'
        assert 'synthetic-integration-key' not in response.text
        assert main(['--db', str(db), 'providers', 'status']) == 0
        assert json.loads(capsys.readouterr().out)['provider'] == 'openai'
        assert client.post(prefix + '/discover', json={'confirmed': True}, headers=headers).json()['discovery_status'] == 'ok'
        assert main(['--db', str(db), 'providers', 'configure', 'ollama']) == 0
        assert client.get(prefix).json()['provider'] == 'ollama'
        assert client.put(prefix, json={'provider': 'ollama', 'endpoint': 'https://ollama.com'}, headers=headers).status_code == 403
        assert client.get(prefix).json()['live_inference_authorized'] is False


def test_workspace_store_identity_isolated(tmp_path):
    a = service_for(tmp_path / 'workspace.db')
    b = service_for(tmp_path / 'workspace.sqlite3')
    assert a.path != b.path
    assert a.store.target != b.store.target
    assert a.store.target == service_for(tmp_path / 'workspace.db').store.target


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows Credential Manager only')
def test_windows_credential_roundtrip(tmp_path):
    store = WindowsCredentialStore(tmp_path / 'synthetic-credential')
    try:
        assert store.get() is None
        store.set('synthetic-first-key')
        assert store.get() == 'synthetic-first-key'
        assert WindowsCredentialStore(tmp_path / 'synthetic-credential').get() == 'synthetic-first-key'
        store.set('synthetic-replacement-key')
        assert store.get() == 'synthetic-replacement-key'
        store.remove()
        assert store.get() is None
        store.remove()
    finally:
        store.remove()

def test_explicit_actual_probe_uses_selected_adapter_without_persisting_key(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from vsph_leads.agent_runtime.contracts import ActionProposal, ModelResponse
    secret = 'fixture-local-byok-secret'
    service = service_for(tmp_path / 'probe.db')
    service.configure('gemini', credential_source='session', tool_mode='json')
    service.set_credential(secret)
    state = service.select_model('gemini-test')
    assert state.execution_eligible and state.preflight is None
    probe = Mock(return_value=ModelResponse(actions=[ActionProposal(tool='check', args={'ok':True})]))
    factory = Mock(return_value=SimpleNamespace(model='gemini-test', complete=probe, max_tokens=2048, timeout=60))
    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider', factory)
    status = service.preflight(True)
    assert status.preflight.tool_calling.status == 'supported'
    assert status.preflight.tool_calling.evidence == 'actual'
    assert factory.call_args.args == ('gemini', {'GEMINI_API_KEY': secret})
    assert factory.call_args.kwargs == {'model':'gemini-test','mode':'json'}
    assert probe.call_args.args[0].limits.max_steps == 1
    assert factory.return_value.max_tokens == 256
    assert secret not in service.path.read_text()
    assert service_for(tmp_path / 'probe.db').runtime_configuration()[-1] == 'credential_unavailable'


@pytest.mark.parametrize(('marker','expected'), [
    ('HTTP 400: private provider diagnostic','request_rejected'),
    ('HTTP 401: private provider diagnostic','authentication_failed'),
    ('HTTP 403: private provider diagnostic','permission_denied'),
    ('HTTP 404: private provider diagnostic','model_not_found'),
    ('HTTP 429: private provider diagnostic','rate_limited'),
    ('HTTP 504: private provider diagnostic','timeout'),
    ('TimeoutError','timeout'),
    ('HTTP 503: private provider diagnostic','service_unavailable'),
    ('provider connection error','service_unavailable'),
    ('malformed provider response','malformed_response'),
    ('provider finish reason: MAX_TOKENS','malformed_response'),
    ('unrecognized private provider diagnostic','provider_error'),
])
def test_connection_probe_classifies_failures_without_raw_provider_details(tmp_path, monkeypatch, marker, expected):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from vsph_leads.agent_runtime.contracts import ProviderError
    secret = 'fixture-probe-key-do-not-expose'
    svc = service_for(tmp_path / 'probe.db')
    svc.configure('gemini', credential_source='session')
    svc.set_credential(secret)
    svc.select_model('gemini-fixture')
    complete = Mock(side_effect=ProviderError(marker))
    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider',
        lambda *args, **kwargs: SimpleNamespace(complete=complete))
    status = svc.preflight(True)
    assert status.error_code == expected
    assert status.preflight is None
    assert status.selected_model == 'gemini-fixture'
    assert svc.runtime_configuration()[3] == secret
    complete.assert_called_once()
    for content in (status.model_dump_json(), svc.path.read_text()):
        assert secret not in content and 'private provider diagnostic' not in content


def test_openrouter_alias_selected_from_catalog_is_sent_verbatim(tmp_path, monkeypatch):
    """Use the real HTTP endpoints and runtime adapter; replace only outbound transport."""
    alias = '~z-ai/glm-latest:free'
    regular = 'z-ai/glm-5.3:free'
    outbound = []
    def catalog(self, provider, method, path, **kwargs):
        assert (provider, method, path) == ('openrouter', 'GET', '/api/v1/models')
        return {'data': [{'id': alias}, {'id': regular}]}
    def post(url, headers, body, timeout):
        assert url == 'https://openrouter.ai/api/v1/chat/completions'
        outbound.append(body['model'])
        return {'choices':[{'finish_reason':'tool_calls','message':{'tool_calls':[
            {'id':'call-1','type':'function','function':{'name':'check','arguments':'{"ok":true}'}}]}}]}
    monkeypatch.setattr('vsph_leads.provider_settings.native.NativeTransport.request', catalog)
    monkeypatch.setattr('vsph_leads.agent_runtime.providers._post_json', post)
    db = tmp_path / 'alias.db'
    initialize(db)
    base = 'http://127.0.0.1:8765'
    prefix = '/api/provider-settings'
    with TestClient(create_app(db), base_url=base) as client:
        h = {'Origin':base, 'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
        assert client.put(prefix, json={'provider':'openrouter','credential_source':'session'},headers=h).is_success
        assert client.put(prefix+'/credential',json={'key':'synthetic-alias-key'},headers=h).is_success
        found=client.post(prefix+'/discover',json={'confirmed':True},headers=h).json()
        assert found['discovery_status']=='ok'
        assert [m['model_id'] for m in found['models']]==[alias,regular]
        assert client.put(prefix+'/model',json={'model_id':alias},headers=h).json()['selected_model']==alias
        assert not outbound  # Changing choices never performs paid inference.
        check=client.post(prefix+'/preflight',json={'confirmed':True},headers=h).json()
        assert check['preflight']['tool_calling']['status']=='supported'
        assert outbound==[alias]
        assert client.put(prefix,json={'provider':'groq','credential_source':'session'},headers=h).is_success
        rejected=client.put(prefix+'/model',json={'model_id':alias},headers=h)
        assert rejected.status_code==422 and rejected.json()['error']['code']=='invalid_model_id'


@pytest.mark.parametrize('bad',['~','~vendor','~~vendor/model','~vendor/','~foo/../bar','~vendor/http://x','~vendor/model?debug','a'*201])
def test_malformed_alias_is_not_a_model(bad):
    from vsph_leads.agent_runtime.providers import build_provider
    from vsph_leads.provider_settings.adapters import valid_model_id
    assert not valid_model_id('openrouter',bad)
    with pytest.raises(ValueError,match='valid model ID'):
        build_provider('openrouter',{'OPEN_ROUTER_API_KEY':'synthetic-key'},model=bad)
