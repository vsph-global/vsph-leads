"""Real application UI with injected synthetic Ollama transport; no provider network."""
import os
import socket
import subprocess
import sys
import time

import httpx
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


def serve_fixture(db, port):
    from pathlib import Path
    import uvicorn
    import vsph_leads.app as application
    from vsph_leads.provider_settings.service import service_for

    def factory(path):
        service = service_for(path)
        service.transport = FixtureTransport()
        return service

    application.provider_service_for = factory
    uvicorn.run(application.create_app(Path(db), port), host='127.0.0.1', port=port, proxy_headers=False)


def test_settings_ui_explicit_mocked_preflight(tmp_path):
    db = tmp_path / 'provider-browser.db'
    initialize(db)
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    env.pop('VSPH_PROVIDER_METADATA_AUTHORIZED', None)
    env.pop('OPENAI_API_KEY', None)
    server = subprocess.Popen([sys.executable, '-c',
        'import runpy,sys; runpy.run_path(sys.argv[1])["serve_fixture"](sys.argv[2],int(sys.argv[3]))',
        __file__, str(db), str(port)], env=env)
    try:
        with httpx.Client(trust_env=False) as client:
            for _ in range(100):
                assert server.poll() is None
                try:
                    if client.get(base + '/api/session', timeout=.2).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.1)
            else:
                pytest.fail('Server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                external, writes, errors = [], [], []
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method not in ('GET', 'HEAD') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(base + '/') else route.abort())
                page.on('dialog', lambda dialog: dialog.accept())
                page.goto(base+'/?view=discover')
                expect(page.get_by_role('button', name='Provider settings', exact=True)).to_have_count(0)
                page.get_by_role('button', name='Model', exact=True).click()
                expect(page.get_by_text('Live inference unavailable', exact=True)).to_be_visible()
                expect(page.get_by_text('No provider configured', exact=True)).to_be_visible()
                page.get_by_role('button', name='Manage providers in Operations').click()
                expect(page.get_by_role('button', name='Workspace Operations')).to_have_attribute('aria-current','page')
                panel = page.get_by_role('region', name='Model provider settings')
                expect(panel.get_by_text('Configuration: unconfigured.', exact=False)).to_be_visible()
                assert not writes
                panel.get_by_label('Provider', exact=True).select_option('ollama')
                panel.get_by_role('button', name='Save configuration').click()
                expect(panel.get_by_text('Configuration: configured.', exact=False)).to_be_visible()
                assert len(writes) == 1
                panel.get_by_role('button', name='Discover models').click()
                model = panel.get_by_label('Discovered model')
                expect(model.locator('option', has_text='synthetic:local')).to_have_count(1)
                expect(model.locator('option', has_text='synthetic:cloud')).to_have_count(0)
                model.select_option('synthetic:local')
                panel.get_by_role('button', name='Save model').click()
                preflight = panel.get_by_role('button', name='Request preflight')
                expect(preflight).to_be_enabled()
                preflight.click()
                expect(panel.get_by_text('supported · tested · mocked', exact=True)).to_have_count(2)
                expect(panel.get_by_text('Execution readiness: not authorized.', exact=False)).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path / 'provider-settings-narrow.png'), full_page=True)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.screenshot(path=str(tmp_path / 'provider-settings-desktop.png'), full_page=True)
                page.reload()
                expect(panel.get_by_label('Discovered model')).to_have_value('synthetic:local')
                expect(panel.get_by_text('supported · tested · mocked', exact=True)).to_have_count(2)
                assert not external and not errors
                assert len(writes) == 4
                assert all(url.startswith(base + '/api/provider-settings') for url in writes)
                page.get_by_role('button', name='Workspace Discover').click()
                page.get_by_role('button', name='Model', exact=True).click()
                expect(page.get_by_label('Discovered model')).to_have_value('synthetic:local')
                expect(page.get_by_text('Quota', exact=True)).to_be_visible()
                expect(page.get_by_text('Not available', exact=True)).to_be_visible()
                expect(page.get_by_role('button', name='Save default')).to_be_disabled()
                assert len(writes) == 4
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
