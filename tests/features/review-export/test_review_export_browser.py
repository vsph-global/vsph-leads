"""Real loopback export workflow and download on desktop and narrow viewport."""
import csv
import io
import json
import os
import sqlite3
import subprocess
import sys
import time
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

PORT = 18819
BASE = f'http://127.0.0.1:{PORT}'


def test_export_panel_download_and_focus(tmp_path):
    db = tmp_path / 'export-browser.sqlite3'
    initialize(db)
    with TestClient(create_app(db, PORT), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        def post(path, body):
            r = client.post(path, json=body, headers=headers)
            assert r.status_code in (200, 201), r.text
            return r.json()
        seed = json.loads((ROOT / 'tests/contracts/seed.json').read_text())
        company = post('/api/companies/import', seed)['business']
        path = '/api/companies/' + company['id']
        audit = post(path + '/audits', {'confirmed': True, 'request_id': 'export-browser', 'fixture': 'broken'})
        op = post(path + '/opportunities', {'confirmed': True, 'http_audit_id': audit['id']})
        post(path + '/opportunities/' + op['id'] + '/review', {'disposition': 'approved', 'reason': 'Synthetic fixture', 'operator': 'fixture'})
    def dump():
        with sqlite3.connect(db) as conn:
            return list(conn.iterdump())
    before = dump()
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn,sys; from pathlib import Path; from vsph_leads.app import create_app; '
        'uvicorn.run(create_app(Path(sys.argv[1]), int(sys.argv[2])), host="127.0.0.1", port=int(sys.argv[2]), proxy_headers=False)',
        str(db), str(PORT)], env=dict(os.environ, PYTHONPATH=str(ROOT/'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(BASE + '/api/companies', timeout=.2, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        else:
            pytest.fail('Export browser server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
                errors, external, posts = [], [], []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('request', lambda r: external.append(r.url) if r.url.startswith(('http:', 'https:')) and not r.url.startswith(BASE + '/') else None)
                page.on('request', lambda r: posts.append(r.url) if r.method == 'POST' else None)
                page.goto(BASE + '/?company=' + company['id'])
                detail = page.get_by_role('region', name='Business detail')
                if not detail.get_by_role('button', name='Review', exact=True).is_visible():
                    detail.get_by_role('button', name='Opportunity', exact=True).click()
                detail.get_by_role('button', name='Review', exact=True).click()
                panel = detail.get_by_role('region', name='Export stored opportunities')
                trigger = panel.get_by_role('button', name='Export opportunities', exact=True)
                trigger.focus()
                page.keyboard.press('Enter')
                expect(panel.get_by_role('heading', name='Export stored opportunities')).to_be_focused()
                expect(panel.get_by_text('1 selected (limit 50)')).to_be_visible(timeout=10000)
                contact = panel.get_by_label('Include assessment-linked public business contacts')
                expect(contact).not_to_be_checked()
                page.screenshot(path=str(tmp_path / 'export-desktop.png'), full_page=True)
                with page.expect_download() as download:
                    panel.get_by_role('button', name='Download CSV').click()
                download.value.save_as(str(tmp_path / 'download.csv'))
                rows = list(csv.DictReader(io.StringIO((tmp_path/'download.csv').read_text(encoding='utf-8-sig'))))
                assert len(rows) == 1 and rows[0]['opportunity_id'] == op['id']
                assert rows[0]['human_review'] == 'approved' and rows[0]['contacts_json'] == r'\N'
                page.set_viewport_size({'width': 390, 'height': 844})
                panel.get_by_label('Format').select_option('xlsx')
                # Keep the native control next to its own text at narrow widths.
                for control in panel.locator('input[type=radio], input[type=checkbox]').all():
                    if control.is_visible():
                        box = control.bounding_box()
                        label_box = control.locator('..').bounding_box()
                        assert box['width'] <= 20 and box['height'] <= 20
                        assert abs(box['x'] - label_box['x']) <= 4
                contact.check()
                panel.get_by_role('button', name='Preview export').click()
                expect(panel.get_by_role('heading', name='Export preview — 1 opportunities')).to_be_visible(timeout=10000)
                generate = panel.get_by_role('button', name='Download XLSX')
                expect(generate).to_be_enabled()
                page.screenshot(path=str(tmp_path / 'export-narrow.png'), full_page=True)
                with page.expect_download() as download:
                    generate.click()
                assert download.value.suggested_filename == 'vsph-opportunities.xlsx'
                with ZipFile(download.value.path()) as archive:
                    assert archive.testzip() is None
                    sheet = ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
                ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                cells = [[cell.findtext('x:is/x:t', namespaces=ns) or cell.findtext('x:v', namespaces=ns)
                          for cell in row] for row in sheet.findall('x:sheetData/x:row', ns)]
                record = dict(zip(*cells))
                assert record['assessment_id'] == op['assessment_id'] and record['contacts_json'] == '[]'
                panel.get_by_role('button', name='Close export panel').click()
                expect(trigger).to_be_focused()
                assert not errors and not external
                assert posts and all(url.startswith(BASE + '/api/exports/') for url in posts)
                # Direct CSV previews once; explicit XLSX preview must be reused, not silently replaced.
                assert posts.count(BASE + '/api/exports/preview') == 2
                assert posts.count(BASE + '/api/exports/generate') == 2
            finally:
                browser.close()
        assert dump() == before
    finally:
        server.terminate()
        server.wait(timeout=10)
