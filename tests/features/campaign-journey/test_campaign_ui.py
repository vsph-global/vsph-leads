"""Real local HTTP/Chromium operator journey; uses built frontend, no external sites."""
from contextlib import contextmanager
import os
import socket
import threading
import time

import pytest
import uvicorn
from playwright.sync_api import sync_playwright, expect

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize


@contextmanager
def serve(db):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(db, port=port),
            host='127.0.0.1', port=port, log_level='warning', proxy_headers=False,
            timeout_graceful_shutdown=3))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(.05)
            assert server.started, 'Local app did not start'
            yield f'http://127.0.0.1:{port}'
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive(), 'Local app did not stop'


def test_campaign_not_exposed_in_lead_generation_workspace(tmp_path):
    """Legacy API/storage may remain, but lead workspace must not promote campaigns."""
    if not (ROOT / 'frontend' / 'dist' / 'index.html').is_file():
        pytest.skip('Build frontend before lead workspace acceptance')
    db = tmp_path / 'lead-workspace.sqlite3'
    initialize(db)
    with serve(db) as base, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,
            chromium_sandbox=True, args=[
                '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                '--no-proxy-server',
            ])
        context = browser.new_context(viewport={'width': 1366, 'height': 768})
        errors, external, campaign_requests = [], [], []

        def guard(route):
            if route.request.url.startswith(base + '/'):
                if '/api/campaigns' in route.request.url:
                    campaign_requests.append(route.request.url)
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        context.route('**/*', guard)
        try:
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + '/?view=campaigns')
            expect(page.get_by_role('heading', name='Overview', exact=True)).to_be_visible()
            expect(page.get_by_role('button', name='Workspace Campaigns')).to_have_count(0)
            page.goto(base + '/?view=discover')
            expect(page.get_by_role('button', name='Find leads', exact=True)).to_be_visible()
            page.get_by_role('button', name='New research', exact=True).click()
            expect(page.get_by_role('button', name='Configure campaign', exact=True)).to_have_count(0)
            expect(page.get_by_role('button', name='Web search', exact=True)).to_be_visible()
            assert not campaign_requests and not external and not errors
        finally:
            context.close()
            browser.close()
