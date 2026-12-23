"""Real application UI with injected synthetic Ollama transport; no provider network."""
import os
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
import pytest
from playwright.sync_api import expect, sync_playwright

from vsph_leads.db import ROOT, initialize

pytestmark = pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')


class FixtureTransport:
    evidence = 'mocked'

    def request(self, provider, method, path, *, key=None, body=None):
        assert provider == 'ollama' and key is None
        if path == '/api/tags':
            return {'models': [
                {'model': 'synthetic:local', 'size': 100, 'digest': 'a' * 64, 'details': {'format': 'gguf'}},
                {'model': 'synthetic:cloud', 'remote_host': 'https://ollama.com'},
            ]}
        if path == '/api/show':
            return {'capabilities': ['completion', 'tools'], 'model_info': {
                'general.architecture': 'synthetic', 'synthetic.context_length': 2048}}
        assert path == '/api/chat' and body is not None
        if 'tools' in body:
            return {'done': True, 'message': {'tool_calls': [
                {'function': {'name': 'check', 'arguments': {'ok': True}}}]}}
        return {'done': True, 'message': {'content': '{"ok":true}'}}


def test_settings_ui_explicit_mocked_preflight(tmp_path, monkeypatch):
    import vsph_leads.app as application
    from vsph_leads.provider_settings.service import service_for

    def factory(path):
        service = service_for(path)
        service.transport = FixtureTransport()
        return service

    db = tmp_path / 'provider-browser.db'
    initialize(db)
    monkeypatch.setattr(application, 'provider_service_for', factory)
    monkeypatch.delenv('VSPH_PROVIDER_METADATA_AUTHORIZED', raising=False)
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    base = 'http://127.0.0.1:8765'
    # No listening socket or network: use the real ASGI app, backed by its temporary DB.
    with TestClient(application.create_app(db, 8765), base_url=base) as api:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                external, writes, errors = [], [], []
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method not in ('GET', 'HEAD') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                def dispatch(route):
                    request = route.request
                    if not request.url.startswith(base + '/'):
                        return route.abort()
                    url = urlsplit(request.url)
                    path = url.path + ('?' + url.query if url.query else '')
                    headers = {k: v for k, v in request.all_headers().items()
                               if k in ('content-type', 'origin', 'sec-fetch-site', 'x-csrf-token')}
                    response = api.request(request.method, path, headers=headers, content=request.post_data_buffer)
                    return route.fulfill(status=response.status_code, body=response.content,
                                         content_type=response.headers.get('content-type', 'application/octet-stream'))

                page.route('**/*', dispatch)
                page.on('dialog', lambda dialog: dialog.accept())
                page.goto(base+'/?view=discover')
                expect(page.get_by_role('button', name='Provider settings', exact=True)).to_have_count(0)
                # Searching stored records is model-free, including after a provider is configured.
                expect(page.get_by_role('button', name='Model', exact=True)).to_have_count(0)
                expect(page.get_by_role('button', name='Find new leads', exact=True)).to_be_visible()
                page.get_by_role('button', name='Open workspace menu').click()
                page.get_by_role('button', name='Workspace Settings').click()
                panel = page.get_by_role('region', name='Model provider settings')
                expect(panel.get_by_text('Choose a provider and save your API key.', exact=True)).to_be_visible()
                expect(panel.get_by_label('Credential source')).to_have_count(0)
                expect(panel.get_by_label('API key', exact=True)).to_be_visible()
                assert not writes
                panel.get_by_label('Provider', exact=True).select_option('ollama')
                panel.get_by_role('button', name='Connect Ollama').click()
                expect(panel.get_by_text('Choose a model to start research.', exact=True)).to_be_visible()
                assert len(writes) == 1
                panel.get_by_role('button', name='Discover models').click()
                model = panel.get_by_label('Discovered model')
                expect(model.locator('option', has_text='synthetic:local')).to_have_count(1)
                expect(model.locator('option', has_text='synthetic:cloud')).to_have_count(0)
                model.select_option('synthetic:local')
                panel.get_by_role('button', name='Save model').click()
                preflight = panel.get_by_role('button', name='Test connection')
                expect(preflight).to_be_enabled()
                preflight.click()
                expect(panel.get_by_text('Connection test passed.', exact=True)).to_be_visible()
                panel.get_by_text('Advanced', exact=True).click()
                expect(panel.get_by_text('supported · tested · mocked', exact=True)).to_be_visible()
                expect(panel.get_by_role('term').filter(has_text='Tool calling')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path / 'provider-settings-narrow.png'), full_page=True)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.screenshot(path=str(tmp_path / 'provider-settings-desktop.png'), full_page=True)
                page.reload()
                expect(panel.get_by_label('Discovered model')).to_have_value('synthetic:local')
                expect(panel.get_by_text('Connection test passed.', exact=True)).to_be_visible()
                assert not external and not errors
                assert len(writes) == 4
                assert all(url.startswith(base + '/api/provider-settings') for url in writes)
                page.get_by_role('button', name='Workspace Discover').click()
                expect(page.get_by_role('button', name='Model', exact=True)).to_have_count(0)
                expect(page.get_by_role('button', name='Find new leads', exact=True)).to_be_visible()
                expect(page.get_by_role('button', name='Save default')).to_have_count(0)
                assert len(writes) == 4
            finally:
                browser.close()
