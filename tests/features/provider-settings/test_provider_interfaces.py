import argparse
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from vsph_leads.provider_settings.cli import register, run
from vsph_leads.provider_settings.router import router
from vsph_leads.provider_settings.service import SettingsService
from vsph_leads.provider_settings.native import NativeTransport


class Store:
    value = None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value

    def remove(self):
        self.value = None


def test_api_and_cli_share_settings_without_leaking_key(tmp_path, monkeypatch, capsys):
    service = SettingsService(tmp_path / 'settings.json', Store(), NativeTransport())
    app = FastAPI()
    app.state.provider_settings = service
    app.include_router(router)
    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(dest='command', required=True))
    prefix = '/api/provider-settings'
    with TestClient(app) as client:
        assert client.put(prefix, json={'provider': 'openai', 'credential_source': 'store'}).status_code == 200
        monkeypatch.setattr('getpass.getpass', lambda _: 'synthetic-secret-sentinel')
        assert run(parser.parse_args(['providers', 'set-credential']), service) == 0
        output = capsys.readouterr().out
        assert 'synthetic-secret-sentinel' not in output
        assert json.loads(output)['credential_status'] == 'present'
        assert client.get(prefix).json()['credential_status'] == 'present'
        response = client.put(prefix + '/credential', json={'key': 'replacement-secret-sentinel'})
        assert response.status_code == 200 and 'replacement-secret-sentinel' not in response.text
        malformed = client.put(prefix + '/credential', json={'key': {'private': 'malformed-secret-sentinel'}})
        assert malformed.status_code == 422 and 'malformed-secret-sentinel' not in malformed.text
        assert client.post(prefix + '/discover', json={'confirmed': False}).status_code == 403
        assert client.post(prefix + '/discover', json={'confirmed': True}).json()['error_code'] == 'execution_denied'
        assert client.post(prefix + '/credential/remove', json={'confirmed': True}).json()['credential_status'] == 'missing'
        assert run(parser.parse_args(['providers', 'status']), service) == 0
        assert json.loads(capsys.readouterr().out)['credential_status'] == 'missing'


def test_explicit_activation_returns_nonsecret_saved_summaries(tmp_path):
    service = SettingsService(tmp_path / 'settings.json', Store(), NativeTransport())
    app = FastAPI()
    app.state.provider_settings = service
    app.include_router(router)
    prefix = '/api/provider-settings'
    with TestClient(app) as client:
        for provider, key, model, mode in (
            ('groq','groq-test-key','groq-model','native'),
            ('gemini','gemini-test-key','gemini-model','json'),
        ):
            assert client.put(prefix,json={'provider':provider,'credential_source':'session','tool_mode':mode}).is_success
            assert client.put(prefix+'/credential',json={'key':key}).is_success
            assert client.put(prefix+'/model',json={'model_id':model}).is_success
        assert client.post(prefix+'/activate',json={'provider':'nvidia'}).status_code == 422
        response = client.post(prefix+'/activate',json={'provider':'groq'})
        assert response.is_success
        assert response.json()['provider']=='groq'
        assert response.json()['selected_model']=='groq-model'
        saved = response.json()['saved_providers']
        assert {p['provider'] for p in saved} == {'groq','gemini'}
        assert all(p['credential_status']=='present' for p in saved)
        assert all(set(p)=={'provider','credential_source','credential_status','selected_model','tool_mode'} for p in saved)
        assert 'profiles' not in response.json()
        assert 'groq-test-key' not in response.text and 'gemini-test-key' not in response.text
        response = client.post(prefix+'/activate',json={'provider':'gemini'})
        assert response.json()['selected_model']=='gemini-model' and response.json()['tool_mode']=='json'
        assert service.runtime_configuration()[3]=='gemini-test-key'
