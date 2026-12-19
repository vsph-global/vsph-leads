"""Contextual UI integration with actual browser capture and isolated database."""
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
def test_contextual_browser_audit(tmp_path):
    db=tmp_path/'browser-ui.db'
    initialize(db)
    base='http://127.0.0.1:18779'
    with TestClient(create_app(db,18779),base_url=base) as client:
        h={'Origin':base,'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
        company=client.post('/api/companies/import',json=json.loads((ROOT/'tests/contracts/seed.json').read_text()),headers=h).json()['business']
        a=client.post('/api/companies/'+company['id']+'/audits',json={'request_id':'ui-http','confirmed':True,'fixture':'healthy'},headers=h).json()
    server=subprocess.Popen([sys.executable,'-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18779),host="127.0.0.1",port=18779,proxy_headers=False)',str(db)],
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
            browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,chromium_sandbox=True)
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
                if not detail.get_by_role('button', name='Audit', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Audit', exact=True).click()
                section=detail.get_by_role('region',name='Browser audit')
                expect(section.get_by_text('No stored browser audits.')).to_be_visible()
                button=section.get_by_role('button',name='Run browser audit',exact=True)
                expect(button).to_be_disabled()
                section.get_by_label('Passing HTTP audit').select_option(a['id'])
                section.get_by_label('Browser fixture').select_option('overflow')
                expect(button).to_be_disabled()
                assert not writes
                section.get_by_label('Confirm offline synthetic browser execution').check()
                button.click()
                expect(section.get_by_text('Synthetic browser audit saved: completed.')).to_be_visible(timeout=60000)
                expect(section.get_by_text('1 stored browser audits',exact=True)).to_be_visible(timeout=60000)
                mobile=section.get_by_alt_text('Controlled fictional Aster Forge mobile capture')
                mobile.scroll_into_view_if_needed()
                expect(mobile).to_be_visible()
                page.wait_for_function("document.querySelector('img[alt=\"Controlled fictional Aster Forge mobile capture\"]').naturalWidth===390")
                section.get_by_text('Browser checks and evidence (5)',exact=True).last.click()
                expect(section.get_by_role('heading',name='A-06 · finding')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                detail.get_by_role('button',name='Back to results').click()
                expect(card).to_be_focused()
                page.goto(base+'/?company='+company['id'])
                if not detail.get_by_role('button', name='Audit', exact=True).is_visible():
                    detail.get_by_role('button', name='Research', exact=True).click()
                detail.get_by_role('button', name='Audit', exact=True).click()
                expect(section.get_by_text('1 stored browser audits',exact=True)).to_be_visible()
                page.set_viewport_size({'width':1440,'height':900})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path/'stored-browser-audit.png'))
                assert len(writes)==1 and not external and not errors
            finally: browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
