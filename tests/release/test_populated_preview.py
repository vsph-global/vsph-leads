"""Populated sample workspace must never read or mutate the real workspace."""
import os
import re
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:8765'
MARKER = 'Fictional data · read-only · not your workspace'
pytestmark = pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')


def test_populated_preview_routes_and_isolation(tmp_path):
    db = tmp_path / 'preview-isolation.db'
    initialize(db)
    with TestClient(create_app(db,8765),base_url=BASE,client=('127.0.0.1', 52000)) as api, sync_playwright() as p:
        assert api.get('/api/companies').json()['total'] == 0
        initial_provider = api.get('/api/provider-settings').json()
        assert "connect-src 'none'" in api.get('/preview').headers['content-security-policy']
        assert "connect-src 'self'" in api.get('/').headers['content-security-policy']
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        context = browser.new_context(reduced_motion='reduce')
        page = context.new_page()
        blocked, errors = [], []
        page.on('pageerror', lambda error:errors.append(str(error)))
        page.on('console',lambda message:errors.append(message.text) if message.type=='error' and 'connect-src' in message.text else None)

        def serve(route):
            req=route.request
            if not req.url.startswith(BASE+'/') or '/api/' in req.url or req.method not in ('GET','HEAD'):
                blocked.append((req.method,req.url));return route.abort()
            url=urlsplit(req.url)
            path=url.path+('?' + url.query if url.query else '')
            response=api.request(req.method,path)
            selected={k:v for k,v in response.headers.items() if k in ('content-type','content-security-policy','cache-control')}
            return route.fulfill(status=response.status_code,body=response.content,headers=selected)

        context.route('**/*',serve)
        surfaces=(('Overview','overview'),('Discover','discover'),('Knowledge','knowledge'),('Settings','settings'))
        try:
            for width in (320,390,768,1440):
                for title,slug in surfaces:
                    page.set_viewport_size({'width':width,'height':900})
                    page.goto(BASE+'/preview?view='+slug,wait_until='networkidle')
                    expect(page.get_by_role('heading',level=1,name=title,exact=True)).to_be_visible()
                    expect(page.get_by_text(MARKER,exact=True)).to_have_count(1)
                    expect(page.get_by_role('link',name='Exit preview',exact=False)).to_be_visible()
                    expect(page.get_by_role('main')).to_have_count(1)
                    if slug=='overview':
                        expect(page.get_by_role('heading',name='Opportunity intelligence')).to_be_visible()
                        expect(page.get_by_text('Cedar & Vale Dental',exact=False).first).to_be_visible()
                    elif slug=='discover':
                        expect(page.get_by_role('button',name=re.compile('Cedar & Vale Dental')).first).to_be_visible()
                    elif slug=='knowledge':
                        expect(page.get_by_role('heading',name='Service catalog',exact=True)).to_be_visible()
                        expect(page.get_by_text('Current version v2',exact=True)).to_be_visible()
                    else:
                        panel=page.get_by_role('region',name='AI connection')
                        expect(panel).to_be_visible()
                        expect(panel.get_by_role('button',name='Inspect connection',exact=True)).to_be_visible()
                        expect(panel.get_by_label('Provider',exact=True)).to_be_hidden()
                        expect(page.get_by_role('heading',name='System health',exact=True)).to_be_visible()
                        expect(page.get_by_role('button',name='Backup now',exact=True)).to_be_hidden()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,slug)
                    assert page.evaluate("""()=>{const ids=[...document.querySelectorAll('[id]')].map(e=>e.id);return new Set(ids).size===ids.length}"""),(width,slug)
                    if width in (390,1440):
                        page.screenshot(path=str(tmp_path/f'populated-{slug}-{width}.png'),full_page=True)
                    assert not blocked and not errors,(slug,blocked,errors)
            # Navigate all four from one sample document, including the global
            # assistant. No reload into a live view or accidental session fetch.
            page.set_viewport_size({'width':1440,'height':900})
            for title,slug in surfaces:
                page.get_by_role('button',name='Workspace '+title,exact=True).click()
                expect(page.get_by_role('heading',level=1,name=title,exact=True)).to_be_visible()
                assert urlsplit(page.url).path=='/preview'
                expect(page.get_by_text(MARKER,exact=True)).to_have_count(1)
            page.get_by_role('button',name='Ask AI',exact=True).click()
            assistant=page.get_by_role('complementary',name='Ask AI assistant')
            expect(assistant).to_be_visible()
            expect(assistant.get_by_role('button',name='Close Ask AI')).to_be_visible()
            assistant.get_by_role('button',name='Close Ask AI').click()
            expect(page.get_by_role('button',name='Ask AI',exact=True)).to_be_focused()
            assert not blocked and not errors,(blocked,errors)
            assert api.get('/api/companies').json()['total']==0
            assert api.get('/api/provider-settings').json()==initial_provider
        finally:
            context.close();browser.close()
