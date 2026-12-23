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


def test_multiple_saved_providers_restore_independent_keys_models_and_modes(tmp_path):
    from collections import defaultdict
    path = tmp_path / 'settings.json'
    vaults = defaultdict(FakeStore)
    transport = FixtureTransport()
    svc = SettingsService(path, FakeStore(), transport, store_factory=vaults.__getitem__)
    svc.configure('openai', credential_source='store', tool_mode='json')
    svc.set_credential('saved-openai-key')
    svc.select_model('openai-fixture')
    svc.configure('gemini', credential_source='store')
    svc.set_credential('saved-gemini-key')
    svc.select_model('gemini-fixture')
    svc.configure('groq', credential_source='session')
    svc.set_credential('saved-groq-session')
    svc.select_model('groq-fixture')
    assert not transport.calls
    status = svc.status()
    assert {p.provider for p in status.saved_providers} == {'openai','gemini','groq'}
    assert all(p.credential_status == 'present' for p in status.saved_providers)
    svc.activate('openai')
    assert svc.runtime_configuration() == ('openai','openai-fixture','json','saved-openai-key',None)
    svc.activate('gemini')
    assert svc.runtime_configuration() == ('gemini','gemini-fixture','native','saved-gemini-key',None)
    svc.activate('groq')
    assert svc.runtime_configuration() == ('groq','groq-fixture','native','saved-groq-session',None)
    svc.clear()
    assert svc.runtime_configuration()[-1] == 'provider_cleared'
    assert len(svc.status().saved_providers) == 3
    svc.activate('openai')
    svc.remove_credential()
    assert svc.runtime_configuration()[-1] == 'credential_unavailable'
    assert vaults['gemini'].value == 'saved-gemini-key'
    assert svc.activate('gemini').credential_status == 'present'
    assert svc.activate('groq').credential_status == 'present'
    # A new server process can still find secure keys, but session keys expire.
    restarted = SettingsService(path, FakeStore(), transport, store_factory=vaults.__getitem__)
    assert restarted.activate('gemini').credential_status == 'present'
    assert restarted.runtime_configuration()[3] == 'saved-gemini-key'
    assert restarted.activate('groq').credential_status == 'missing'
    assert restarted.runtime_configuration()[-1] == 'credential_unavailable'
    assert restarted.activate('openai').credential_status == 'missing'
    with pytest.raises(ProviderFailure, match='request_rejected'):
        restarted.activate('nvidia')
    for sentinel in ('saved-openai-key','saved-gemini-key','saved-groq-session'):
        assert sentinel not in path.read_text()
        assert sentinel not in restarted.status().model_dump_json()
    assert not transport.calls


def test_legacy_active_profile_migrates_and_source_changes_preserve_preferences(tmp_path):
    path = tmp_path / 'settings.json'
    # Old JSON deliberately contains no profile map.
    path.write_text('{"schema_version":1,"revision":4,"provider":"gemini",'
        '"credential_source":"session","selected_model":"old-model","tool_mode":"json"}')
    from collections import defaultdict
    vaults = defaultdict(FakeStore)
    svc = SettingsService(path, FakeStore(), NativeTransport(), store_factory=vaults.__getitem__)
    assert svc.status().saved_providers[0].selected_model == 'old-model'
    svc.configure('groq', credential_source='session')
    svc.set_credential('groq-fixture-key')
    svc.select_model('groq-model')
    assert svc.activate('gemini').selected_model == 'old-model'
    assert svc.status().tool_mode == 'json'
    # A new key source should not erase the selected model or override tool mode.
    svc.configure('gemini',credential_source='store')
    svc.set_credential('new-gemini-key')
    assert svc.runtime_configuration() == ('gemini','old-model','json','new-gemini-key',None)
    assert svc.activate('groq').selected_model == 'groq-model'
    assert svc.runtime_configuration()[3] == 'groq-fixture-key'
