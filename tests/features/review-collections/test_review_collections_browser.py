"""Real loopback UI: record a review for a qualified opportunity, reopen and verify persistence."""
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.contact_research.service import ContactService
from vsph_leads.qualification.contracts import EvaluateRequest
from vsph_leads.qualification.service import QualificationService

BASE = 'http://127.0.0.1:18774'
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'


def review_rows(db: Path) -> int:
    with sqlite3.connect(db) as connection:
        return connection.execute('SELECT COUNT(*) FROM opportunity_reviews').fetchone()[0]


def test_review_queue_persists_after_reopen(tmp_path):
    db = tmp_path/'review-browser.db'
    initialize(db)
    base = 'http://127.0.0.1:18774'
    with TestClient(create_app(db, 18774), base_url=base) as client:
        headers = {'Origin': base, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        company = client.post('/api/companies/import',
                              json=json.loads((ROOT/'tests/contracts/seed.json').read_text()),
                              headers=headers).json()['business']
    engine = __import__('vsph_leads.db', fromlist=['engine_for']).engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    audit_result = audit.run(ASTER_ID, AuditRequest(request_id='browser-audit', confirmed=True,
                                                    fixture='healthy', request_limit=8))
    qualification = QualificationService(engine, discovery, audit, None, None, ContactService(engine, discovery))
    qualification.evaluate(ASTER_ID, EvaluateRequest(confirmed=True, http_audit_id=audit_result.id))
    engine.dispose()
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18774),host="127.0.0.1",port=18774,proxy_headers=False)', str(db)],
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
                if not detail.get_by_role('button', name='Review', exact=True).is_visible():
                    detail.get_by_role('button', name='Opportunity', exact=True).click()
                detail.get_by_role('button', name='Review', exact=True).click()
                review = detail.get_by_role('region', name='Review queue')
                expect(review.get_by_text('No reviews recorded for this company.')).to_be_visible()

                review.get_by_label('Disposition').select_option('approved')
                review.get_by_label('Reason (required)').fill('Supported navigation finding.')
                review.get_by_role('button', name='Record Approved').click()
                current = review.locator('div:has(> h4:has-text("Current review"))')
                expect(current.get_by_text('approved', exact=True)).to_be_visible(timeout=10000)
                expect(current.get_by_text('Supported navigation finding.', exact=True)).to_be_visible()
                expect(review.get_by_role('listitem').filter(has_text='approved')).to_be_visible()
                assert review_rows(db) == 1

                page.close()
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base+'/') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(base+'/?company='+company['id'])
                detail = page.get_by_role('region', name='Business detail')
                if not detail.get_by_role('button', name='Review', exact=True).is_visible():
                    detail.get_by_role('button', name='Opportunity', exact=True).click()
                detail.get_by_role('button', name='Review', exact=True).click()
                review = detail.get_by_role('region', name='Review queue')
                current = review.locator('div:has(> h4:has-text("Current review"))')
                expect(current.get_by_text('approved', exact=True)).to_be_visible(timeout=10000)
                expect(current.get_by_text('operator', exact=True)).to_be_visible()
                assert review_rows(db) == 1

                assert not external and not errors
                assert writes and all(url.startswith(base+'/api/companies/') for url in writes)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.screenshot(path=str(tmp_path/'review.png'), full_page=True)
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
