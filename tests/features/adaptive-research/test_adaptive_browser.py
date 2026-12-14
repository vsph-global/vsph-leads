"""Loopback browser workflow with the real independent worker."""
import json
import os
import subprocess
import sys
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

pytestmark = pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(),reason='Build frontend first')


def test_adaptive_investigation_browser(tmp_path):
    db=tmp_path/'adaptive-browser.sqlite3'
    initialize(db)
    port=18773
    base=f'http://127.0.0.1:{port}'
    with TestClient(create_app(db,port),base_url=base) as client:
        h={'Origin':base,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
        company=client.post('/api/companies/import',json=json.loads((ROOT/'tests/contracts/seed.json').read_text()),headers=h).json()['business']
        response=client.post('/api/companies/'+company['id']+'/audits',json={'request_id':'broken-browser','confirmed':True,'fixture':'broken'},headers=h)
        assert response.status_code==200
        audit_id=response.json()['id']
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'))
    server=subprocess.Popen([sys.executable,'-c',
        'import sys, uvicorn; from pathlib import Path; from vsph_leads.app import create_app; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18773),host="127.0.0.1",port=18773,proxy_headers=False)',str(db)],env=env)
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(base+'/api/session',timeout=.2).status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        else:pytest.fail('Loopback server did not start')
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page=browser.new_page(viewport={'width':390,'height':844})
                errors,external=[],[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('request',lambda r:external.append(r.url) if not r.url.startswith(base+'/') else None)
                page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base+'/') else route.abort())
                page.goto(base+'/?company='+company['id'])
                detail=page.get_by_role('region',name='Business detail')
                if not detail.get_by_role('button', name='Investigation', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Investigation', exact=True).click()
                section=detail.get_by_role('region',name='Adaptive investigation')
                audit_control=section.get_by_role('combobox',name='Stored audit',exact=True)
                expect(audit_control).to_be_visible()
                expect(audit_control).to_have_accessible_name('Stored audit')
                section.get_by_label('Stored audit',exact=True).select_option(audit_id)
                expect(audit_control).to_have_value(audit_id)
                provider_control=section.get_by_role('combobox',name='Mock provider',exact=True)
                expect(provider_control).to_have_accessible_name('Mock provider')
                section.get_by_label('Mock provider',exact=True).select_option('openai')
                expect(provider_control).to_have_value('openai')
                section.get_by_role('button',name='Save investigation draft').click()
                expect(section.get_by_text('Draft saved. No investigation has started.')).to_be_visible()
                section.get_by_label('Confirm mock investigation').check()
                section.get_by_role('button',name='Start investigation').click()
                expect(section.get_by_text('Queued. Start the independent local worker to execute.')).to_be_visible()
                worker=subprocess.run([sys.executable,'-c','import sys; from vsph_leads.cli import main; sys.exit(main(sys.argv[1:]))',
                    '--db',str(db),'run-worker','--once'],env=env,capture_output=True,text=True,timeout=60)
                assert worker.returncode==0,worker.stderr
                expect(section.get_by_text('Stored result',exact=True)).to_be_visible(timeout=10000)
                expect(section.get_by_text('MODEL COMPLETED',exact=True)).to_have_count(2)
                expect(section.get_by_text('RUN TERMINATED',exact=True)).to_be_visible()
                expect(section.get_by_text('Event stream: ended.')).to_be_visible()
                if not detail.get_by_role('button', name='Audit', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Audit', exact=True).click()
                expect(detail.get_by_role('region',name='Durable audit run').get_by_text('No saved drafts for this company.')).to_be_visible()
                if not detail.get_by_role('button', name='Investigation', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Investigation', exact=True).click()
                section.get_by_role('button',name='fixture-openai-v1',exact=False).click()
                section.get_by_role('button',name='completed · attempt 1').click()
                expect(section.get_by_text('RUN TERMINATED',exact=True)).to_be_visible(timeout=10000)
                assert not errors and not external
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
