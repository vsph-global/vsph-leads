"""Real loopback UI: contact-research draft, confirmed run, worker, replay, cancel."""
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

pytestmark = pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(), reason='Build frontend first')


def contact_run_rows(db: Path) -> int:
    with sqlite3.connect(db) as connection:
        return connection.execute('SELECT COUNT(*) FROM contact_runs').fetchone()[0]


def test_contact_research_survives_browser_close(tmp_path):
    db = tmp_path/'contact-research-browser.db'
    initialize(db)
    base = 'http://127.0.0.1:18772'
    with TestClient(create_app(db, 18772), base_url=base) as client:
        headers = {'Origin': base, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        company = client.post('/api/companies/import',
                              json=json.loads((ROOT/'tests/contracts/seed.json').read_text()),
                              headers=headers).json()['business']
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18772),host="127.0.0.1",port=18772,proxy_headers=False)', str(db)],
        env=dict(os.environ, PYTHONPATH=str(ROOT/'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(base+'/api/companies', timeout=.2).status_code == 200:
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
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base+'/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method == 'POST' else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(base+'/?company='+company['id'])
                detail = page.get_by_role('region', name='Business detail')
                if not detail.get_by_role('button', name='Contacts', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Contacts', exact=True).click()
                contacts = detail.get_by_role('region', name='Contact research')
                expect(contacts.get_by_text('No supported public business channel or role was found.')).to_be_visible()

                contacts.get_by_role('button', name='Save draft').click()
                expect(contacts.get_by_text('Draft saved.')).to_be_visible()
                expect(contacts.get_by_role('button', name='positive · 8 requests · https://aster.example.test/')).to_be_enabled()
                contacts.get_by_label('Confirm synthetic contact run').check()
                contacts.get_by_role('button', name='Start contact run').click()
                expect(contacts.get_by_text('Queued wait state.')).to_be_visible()
                expect(contacts.get_by_text('RUN QUEUED', exact=True)).to_be_visible()
                expect(contacts.get_by_text('RUN STARTED', exact=True)).to_have_count(0)
                assert contact_run_rows(db) == 0

                worker = subprocess.run([sys.executable, '-c',
                    'import sys; from vsph_leads.cli import main; sys.exit(main(sys.argv[1:]))',
                    '--db', str(db), 'run-worker', '--once'],
                    env=dict(os.environ, PYTHONPATH=str(ROOT/'src')),
                    capture_output=True, text=True, timeout=60)
                assert worker.returncode == 0, worker.stderr
                assert json.loads(worker.stdout)['processed'] == 1
                expect(contacts.get_by_text('completed', exact=True)).to_be_visible(timeout=10000)
                expect(contacts.get_by_text('RUN TERMINATED', exact=True)).to_be_visible()
                expect(contacts.get_by_text('TOOL COMPLETED', exact=True)).to_be_visible()
                expect(contacts.get_by_text('Event stream: ended.')).to_be_visible()
                assert contact_run_rows(db) == 1

                contacts.get_by_label('Confirm synthetic contact run').check()
                contacts.get_by_role('button', name='Start contact run').click()
                expect(contacts.get_by_text('Queued wait state.')).to_be_visible()
                contacts.get_by_role('button', name='Stop run').click()
                expect(contacts.get_by_text('cancelled', exact=True)).to_be_visible(timeout=10000)
                expect(contacts.get_by_text('cancelled by user', exact=True)).to_be_visible()
                assert contact_run_rows(db) == 1
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

                page.close()
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base+'/') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(base+'/?company='+company['id'])
                detail = page.get_by_role('region', name='Business detail')
                if not detail.get_by_role('button', name='Contacts', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Contacts', exact=True).click()
                contacts = detail.get_by_role('region', name='Contact research')
                contacts.get_by_role('button', name='positive · 8 requests · https://aster.example.test/').click()
                contacts.get_by_role('button', name='completed · attempt 1').click()
                expect(contacts.get_by_text('RUN QUEUED', exact=True)).to_be_visible(timeout=10000)
                expect(contacts.get_by_text('Sequence 1', exact=False)).to_be_visible()
                expect(contacts.get_by_text('RUN TERMINATED', exact=True)).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

                assert not external and not errors
                assert writes and all(url.startswith(base+'/api/durable/') for url in writes)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.screenshot(path=str(tmp_path/'contact-research.png'), full_page=True)
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
