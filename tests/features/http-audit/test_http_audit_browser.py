"""Real loopback UI integration; isolated fictional database, never live crawler."""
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

@pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(),reason='Build frontend first')
def test_contextual_synthetic_audit(tmp_path):
    db=tmp_path/'audit-browser.db'
    initialize(db)
    base='http://127.0.0.1:18769'
    with TestClient(create_app(db,18769),base_url=base) as client:
        h={'Origin':base,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
        company=client.post('/api/companies/import',json=json.loads((ROOT/'tests/contracts/seed.json').read_text()),headers=h).json()['business']
    server=subprocess.Popen([sys.executable,'-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18769),host="127.0.0.1",port=18769,proxy_headers=False)',str(db)],
        env=dict(os.environ,PYTHONPATH=str(ROOT/'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(base+'/api/companies',timeout=.2).status_code==200: break
            except httpx.HTTPError: pass
            time.sleep(.1)
        else: pytest.fail('Server not ready')
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page=browser.new_page(viewport={'width':390,'height':844})
                external,writes,errors=[],[],[]
                page.on('request',lambda r: external.append(r.url) if not r.url.startswith(base+'/') else None)
                page.on('request',lambda r: writes.append(r.url) if r.method=='POST' else None)
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto(base+'/?q=Aster')
                card=page.get_by_role('button',name='Aster Forge (fictional)',exact=False)
                expect(card).to_be_enabled()
                card.focus();page.keyboard.press('Enter')
                detail=page.get_by_role('region',name='Business detail')
                detail.get_by_role('button',name='Research',exact=True).click()
                tab=detail.get_by_role('button',name='Audit',exact=True)
                tab.focus();page.keyboard.press('Enter')
                expect(detail.get_by_text('No stored audits on this page.')).to_be_visible()
                assert not writes
                expect(detail.get_by_role('button',name='Run synthetic audit')).to_be_disabled()
                detail.get_by_label('Confirm synthetic fixture replay').check()
                detail.get_by_role('button',name='Run synthetic audit').click()
                expect(detail.get_by_text('1 stored audits',exact=True)).to_be_visible()
                detail.get_by_text('Inspect check results and evidence',exact=False).click()
                expect(detail.get_by_role('heading',name='A-01 · pass')).to_be_visible()
                expect(detail.get_by_role('heading',name='A-06 · not run')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert detail.get_by_role('link').count()==0
                detail.get_by_role('button',name='Back to results').click()
                expect(card).to_be_focused()
                page.goto(base+'/?company='+company['id'])
                if not detail.get_by_role('button', name='Audit', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Audit', exact=True).click()
                expect(detail.get_by_text('1 stored audits',exact=True)).to_be_visible()
                assert len(writes)==1 and not external and not errors
                page.set_viewport_size({'width':1440,'height':900})
                page.screenshot(path=str(tmp_path/'stored-audit.png'))
            finally: browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
