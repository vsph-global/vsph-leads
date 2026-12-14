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
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.service import AuditService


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


def worker_step(db):
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        run_worker(engine, discovery, AuditService(engine, discovery), once=True)
    finally:
        engine.dispose()


def test_campaign_operator_workflow_and_reconnect(tmp_path):
    if not (ROOT / 'frontend' / 'dist' / 'index.html').is_file():
        pytest.skip('Build frontend before campaign UI acceptance')
    db = tmp_path / 'campaign-ui.sqlite3'
    initialize(db)
    with serve(db) as base, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,
            chromium_sandbox=True, args=[
                # Permit the exact IPv4 loopback used by the local app only.
                '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                '--no-proxy-server',
            ])
        context = browser.new_context(viewport={'width':1366,'height':768})
        errors = []
        external = []

        def guard(route):
            if route.request.url.startswith(base + '/'):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        context.route('**/*', guard)
        try:
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base+'/?view=discover')
            page.get_by_role('button', name='New research', exact=True).click()
            page.get_by_role('button', name='Opportunity finder', exact=True).click()
            page.get_by_label('Research query (required)').fill('campaign demo')
            page.get_by_role('button', name='Preview effective plan').click()
            page.get_by_role('button', name='Configure campaign').click()
            expect(page.get_by_role('heading', name='Campaigns', exact=True)).to_be_visible()
            page.get_by_label('Name', exact=True).fill('UI acceptance campaign')
            page.get_by_label('Candidate limit', exact=True).fill('5')
            page.get_by_label('Qualified target', exact=True).fill('3')
            page.get_by_label('Adaptive provider (mock only)').select_option('ollama')
            page.get_by_role('button', name='Preview campaign').click()
            expect(page.get_by_role('region', name='Effective campaign plan')).to_be_visible()
            expect(page.get_by_role('button', name='Launch campaign')).to_be_disabled()
            page.get_by_role('button', name='Save draft').click()
            expect(page.get_by_role('heading', name='Edit saved draft · revision 1')).to_be_visible()
            page.get_by_role('button', name='Preview campaign').click()
            page.get_by_label('I confirm the effective synthetic source, stages, provider and limits.').check()
            page.get_by_role('button', name='Launch campaign').click()
            monitor = page.get_by_role('region', name='Campaign monitor')
            expect(monitor.get_by_role('heading', name='UI acceptance campaign · queued')).to_be_visible(timeout=15000)
            # Run the existing worker against the same database, not the HTTP request.
            worker_step(db)
            expect(monitor.get_by_text('Unique candidates: 4.', exact=False)).to_be_visible(timeout=15000)
            # A reload closes the old EventSource and reopens the same stable run.
            page.reload()
            monitor = page.get_by_role('region', name='Campaign monitor')
            expect(monitor.get_by_text('Unique candidates: 4.', exact=False)).to_be_visible(timeout=15000)
            for _ in range(50):
                worker_step(db)
                if monitor.get_by_role('heading', name='UI acceptance campaign · partial').is_visible():
                    break
            expect(monitor.get_by_role('heading', name='UI acceptance campaign · partial')).to_be_visible(timeout=20000)
            expect(monitor.get_by_text('candidate queue exhausted', exact=False)).to_be_visible()
            expect(monitor.get_by_text('Lumen Tools (fictional)', exact=True).first).to_be_visible()
            expect(monitor.get_by_text('Cedar Instruments (fictional)', exact=True).first).to_be_visible()
            expect(monitor.get_by_text('Sable Components (fictional)', exact=True).first).to_be_visible()
            expect(monitor.get_by_text('Quartz Supply (fictional)', exact=True).first).to_be_visible()
            monitor.get_by_text('Immutable assessment evidence', exact=False).first.click()
            expect(monitor.get_by_text('Rubric', exact=False).first).to_be_visible()
            expect(monitor.get_by_role('link', name='Inspect captured artifact').first).to_be_visible()
            # Narrow layout remains usable and the run remains selected.
            page.set_viewport_size({'width':390,'height':844})
            expect(monitor.get_by_role('heading', name='Campaign progress')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
            page.get_by_role('button', name='Workspace Campaigns').focus()
            assert page.get_by_role('button', name='Workspace Campaigns').evaluate('el => document.activeElement === el')
            # New draft and cancellation without executing source acquisition.
            page.get_by_role('button', name='New draft').click()
            page.get_by_label('Name', exact=True).fill('Cancel demonstration')
            page.get_by_role('button', name='Preview campaign').click()
            page.get_by_label('I confirm the effective synthetic source, stages, provider and limits.').check()
            page.get_by_role('button', name='Launch campaign').click()
            expect(monitor.get_by_role('heading', name='Cancel demonstration · queued')).to_be_visible(timeout=15000)
            monitor.get_by_label('Confirm cancellation of this campaign only').check()
            monitor.get_by_role('button', name='Cancel campaign').click()
            expect(monitor.get_by_role('heading', name='Cancel demonstration · cancelling')).to_be_visible(timeout=15000)
            worker_step(db)
            expect(monitor.get_by_role('heading', name='Cancel demonstration · cancelled')).to_be_visible(timeout=15000)
            assert not errors, errors
            assert not external, external
        finally:
            context.close()
            browser.close()
