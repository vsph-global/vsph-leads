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
        assert client.post(prefix + '/discover', json={'confirmed': True}, headers=headers).json()['error_code'] == 'execution_denied'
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
