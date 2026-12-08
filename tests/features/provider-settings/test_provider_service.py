from pathlib import Path

import pytest

from vsph_leads.provider_settings.adapters import ProviderFailure
from vsph_leads.provider_settings.native import NativeTransport
from vsph_leads.provider_settings.service import SettingsService


class FakeStore:
    value = None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value

    def remove(self):
        self.value = None


class BrokenStore(FakeStore):
    def get(self):
        raise RuntimeError('sentinel-must-not-escape')

    def set(self, value):
        raise RuntimeError(value)


class FixtureTransport:
    evidence = 'mocked'

    def __init__(self):
        self.calls = []

    def request(self, provider, method, path, *, key=None, body=None):
        self.calls.append((provider, method, path))
        assert provider == 'openai' and key == 'synthetic-test-secret'
        if path == '/v1/models':
            return {'data': [{'id': 'synthetic-model'}]}
        if 'tools' in body:
            return {'status': 'completed', 'output': [{'type': 'function_call', 'name': 'check', 'arguments': '{"ok":true}'}]}
        return {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"ok":true}'}]}]}


def test_secret_lifecycle_and_explicit_workflow(tmp_path):
    path = tmp_path / 'settings.json'
    store, transport = FakeStore(), FixtureTransport()
    svc = SettingsService(path, store, transport)
    assert svc.status().provider is None
    svc.configure('openai', credential_source='store')
    assert svc.status().credential_status == 'missing'
    svc.set_credential('synthetic-test-secret')
    assert svc.status().credential_status == 'present'
    assert not transport.calls
    assert 'synthetic-test-secret' not in path.read_text()
    assert 'synthetic-test-secret' not in svc.status().model_dump_json()
    with pytest.raises(ProviderFailure, match='execution_denied'):
        svc.discover(False)
    assert not transport.calls
    svc.discover(True)
    svc.select_model('synthetic-model')
    assert len(transport.calls) == 1
    svc.preflight(True)
    result = svc.status()
    assert result.preflight.structured_output.status == 'supported'
    assert result.preflight.structured_output.evidence == 'mocked'
    assert result.execution_eligible is False
    assert len(transport.calls) == 4
    assert SettingsService(path, store, transport).status().selected_model == 'synthetic-model'
    svc.set_credential('new-synthetic-secret')
    assert svc.status().preflight is None and svc.status().models == []
    svc.remove_credential()
    assert svc.status().credential_status == 'missing'
    assert 'new-synthetic-secret' not in path.read_text()
    assert len(transport.calls) == 4


def test_environment_is_explicit_and_never_falls_back(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-test-secret')
    store = FakeStore()
    svc = SettingsService(tmp_path / 'settings.json', store, FixtureTransport())
    svc.configure('openai', credential_source='store')
    assert svc.status().credential_status == 'missing'
    svc.configure('openai', credential_source='environment')
    assert svc.status().credential_status == 'present'
    with pytest.raises(ProviderFailure, match='request_rejected'):
        svc.set_credential('new-synthetic-secret')
    svc.clear()
    assert svc.status().provider is None


def test_missing_store_and_denied_live_transport(tmp_path):
    svc = SettingsService(tmp_path / 'settings.json', BrokenStore(), NativeTransport())
    svc.configure('openai', credential_source='store')
    assert svc.status().credential_status == 'unavailable'
    with pytest.raises(ProviderFailure, match='credential_store_unavailable') as caught:
        svc.set_credential('synthetic-test-secret')
    assert 'synthetic-test-secret' not in str(caught.value)
    svc.configure('ollama', endpoint='http://127.0.0.1:11434')
    status = svc.discover(True)
    assert status.discovery_status == 'error' and status.error_code == 'execution_denied'
    assert status.models == []
