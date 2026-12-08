"""Built application journey: read-only dashboard, exact handler links and failure states."""
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

pytestmark = pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(),
                               reason='Build frontend first')
BASE = 'http://127.0.0.1:18776'


def snapshot(db):
    with closing(sqlite3.connect(db)) as connection:
        return tuple(connection.iterdump())


def test_overview_real_workspace_and_exact_run_links(tmp_path):
    db = tmp_path/'overview-browser.sqlite3'
    initialize(db)
    with TestClient(create_app(db, 18776), base_url=BASE) as client:
        token = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        def post(path, body, status=200):
            result = client.post(path, headers=token, json=body)
            assert result.status_code == status, result.text
            return result.json()
        company = post('/api/companies/import', json.loads((ROOT/'tests/contracts/seed.json').read_text()))['business']
        cid = company['id']
        other = post('/api/companies/import', {'business_name':'Other fictional business'})['business']
        audit = post(f'/api/companies/{cid}/audits',
                     {'confirmed':True,'request_id':'overview-browser-http','fixture':'broken'})
        post(f'/api/companies/{cid}/opportunities', {'confirmed':True,'http_audit_id':audit['id']})
        runs = []
        for skill, section, monitor in (
            ('website_audit','Audit','Monitor selected run'),
            ('contact_research','Contacts','Monitor selected run'),
            ('deep_investigation','Investigation','Investigation trace'),
        ):
            inputs = {'company_id':cid}
            if skill == 'deep_investigation':
                inputs.update(audit_id=audit['id'],provider='openai',model_limit=4,tool_limit=2)
            draft = post('/api/durable/drafts', {'draft':{'schema_version':1,'skill_id':skill,
                'skill_version':1,'inputs':inputs}}, 201)
            run = post(f"/api/durable/drafts/{draft['id']}/runs",
                       {'confirmed':True,'request_id':'overview-'+skill}, 202)
            # Terminal streams replay and end without an independent worker.
            post(f"/api/durable/runs/{run['id']}/cancel", {})
            runs.append((run['id'],section,monitor))
    before = snapshot(db)
    server = subprocess.Popen([sys.executable,'-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18776),host="127.0.0.1",port=18776,proxy_headers=False)',
        str(db)], env=dict(os.environ,PYTHONPATH=str(ROOT/'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(BASE+'/api/overview',timeout=.2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        else:
            pytest.fail('Server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width':1440,'height':900})
                writes, external, errors = [], [], []
                page.on('request',lambda r:writes.append(r.url) if r.method not in ('GET','HEAD') else None)
                page.on('request',lambda r:external.append(r.url) if not r.url.startswith(BASE+'/') else None)
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(BASE+'/?q=forge')
                expect(page.get_by_role('heading',name='Discover',exact=True)).to_be_visible()
                page.get_by_role('button',name='Workspace Overview').click()
                expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                expect(page.get_by_text('1 stored opportunities · 1 pending review',exact=False)).to_be_visible()
                expect(page.get_by_text('3 terminal runs',exact=False)).to_be_visible()
                page.screenshot(path=str(tmp_path/'overview-desktop.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path/'overview-narrow.png'),full_page=True)
                page.get_by_role('region',name='Recent intelligence table').get_by_role('button',name=company['business_name'],exact=True).click()
                detail = page.get_by_role('region',name='Business detail')
                expect(detail.get_by_role('button',name='Overview',exact=True)).to_have_attribute('aria-pressed','true')
                page.go_back()
                expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                page.get_by_role('button',name='Inspect opportunity').click()
                detail = page.get_by_role('region',name='Business detail')
                expect(detail.get_by_role('button',name='Opportunity',exact=True)).to_have_attribute('aria-pressed','true')
                page.go_back()
                expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                for rid, section, monitor in runs:
                    page.get_by_role('button',name='Open run '+rid,exact=True).click()
                    expect(detail.get_by_role('button',name=section,exact=True)).to_have_attribute('aria-pressed','true')
                    expect(detail.get_by_role('heading',name=monitor)).to_be_visible()
                    expect(detail.get_by_text('Run '+rid,exact=True)).to_be_visible()
                    page.go_back()
                    expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                # A foreign/missing run is never silently replaced by another run.
                page.goto(BASE+f'/?company={cid}&section=Audit&run=missing-run')
                expect(detail.get_by_text('Saved drafts and runs could not be loaded or validated.')).to_be_visible()
                expect(detail.get_by_role('heading',name='Monitor selected run')).to_have_count(0)
                page.goto(BASE+f"/?company={other['id']}&section=Audit&run={runs[0][0]}")
                expect(detail.get_by_text('Saved drafts and runs could not be loaded or validated.')).to_be_visible()
                expect(detail.get_by_role('heading',name='Monitor selected run')).to_have_count(0)
                page.goto(BASE+'/?view=overview&q=forge')
                expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                page.route('**/api/overview',lambda route:route.fulfill(status=503,body='unavailable'))
                page.get_by_role('button',name='Refresh',exact=True).click()
                expect(page.get_by_role('heading',name='Overview unavailable')).to_be_visible()
                expect(page.get_by_role('heading',name='Workspace summary')).to_have_count(0)
                page.unroute('**/api/overview')
                page.route('**/api/overview',lambda route:route.fulfill(status=200,json={'metrics':{}}))
                page.get_by_role('button',name='Retry',exact=True).click()
                expect(page.get_by_role('heading',name='Overview unavailable')).to_be_visible()
                expect(page.get_by_role('heading',name='Workspace summary')).to_have_count(0)
                page.unroute('**/api/overview')
                page.get_by_role('button',name='Retry',exact=True).click()
                expect(page.get_by_role('heading',name='Workspace summary')).to_be_visible()
                page.get_by_role('button',name='Workspace Discover').click()
                expect(page.locator('#query')).to_have_value('forge')
                assert not writes and not external and not errors
            finally:
                browser.close()
        assert snapshot(db) == before
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_empty_overview_real_workspace(tmp_path):
    db = tmp_path/'empty.sqlite3'
    initialize(db)
    before = snapshot(db)
    base = 'http://127.0.0.1:18777'
    server = subprocess.Popen([sys.executable,'-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18777),host="127.0.0.1",port=18777,proxy_headers=False)',
        str(db)], env=dict(os.environ,PYTHONPATH=str(ROOT/'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(base+'/api/overview',timeout=.2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        else:
            pytest.fail('Server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width':390,'height':844})
                page.goto(base+'/?view=overview')
                expect(page.get_by_role('heading',name='Start with stored intelligence')).to_be_visible()
                expect(page.get_by_text('No stored opportunity assessments.')).to_be_visible()
                expect(page.get_by_text('No active runs are stored.')).to_be_visible()
                expect(page.get_by_text('No stored intelligence yet.')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path/'overview-empty.png'),full_page=True)
                page.get_by_role('button',name='Go to Discover',exact=True).click()
                expect(page.get_by_role('heading',name='Discover',exact=True)).to_be_visible()
                page.go_back()
                expect(page.get_by_role('heading',name='Start with stored intelligence')).to_be_visible()
            finally:
                browser.close()
        assert snapshot(db) == before
    finally:
        server.terminate()
        server.wait(timeout=10)
