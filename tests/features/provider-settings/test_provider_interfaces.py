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
