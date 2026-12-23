"""Browser coverage for plain-language Settings and fresh-load navigation."""
import os
import re
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize


@pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_settings_health_and_fresh_sidebar(tmp_path):
    db=tmp_path/'settings.sqlite3'
    initialize(db)
    base='http://127.0.0.1:8765'
    with TestClient(create_app(db,8765),base_url=base) as api, sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page=browser.new_page(viewport={'width':1280,'height':840})
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            def dispatch(route):
                req=route.request
                if not req.url.startswith(base+'/'):
                    route.abort()
                    return
                url=urlsplit(req.url)
                path=url.path+('?' + url.query if url.query else '')
                headers={k:v for k,v in req.all_headers().items() if k in ('content-type','origin','sec-fetch-site','x-csrf-token')}
                response=api.request(req.method,path,headers=headers,content=req.post_data_buffer)
                route.fulfill(status=response.status_code,body=response.content,content_type=response.headers.get('content-type','application/octet-stream'))
            page.route('**/*',dispatch)
            page.goto(base+'/?view=settings')
            health=page.get_by_role('region',name='System health')
            expect(health.get_by_text('Ready',exact=True)).to_be_visible()
            expect(health.get_by_text('Needs setup',exact=True)).to_be_visible()
            expect(health.get_by_text('Not running',exact=True)).to_be_hidden()
            # Native squircle enhancement is progressive; fallback radii and round pills stay intact.
            panel=page.locator('.provider-panel').first
            field=page.locator('#provider-secret')
            pill=health.locator('.ops-chip').first
            expect(panel).to_have_css('border-radius','0px')
            expect(field).to_have_css('border-radius','6px')
            expect(pill).to_have_css('border-radius','999px')
            expect(panel).to_have_css('clip-path','none')
            if page.evaluate("CSS.supports('corner-shape','squircle')"):
                squircle=re.compile(r'^(?:squircle|superellipse\(2\))$')
                round_shape=re.compile(r'^(?:round|superellipse\(1\))$')
                expect(panel).to_have_css('corner-shape',squircle)
                expect(field).to_have_css('corner-shape',squircle)
                expect(pill).to_have_css('corner-shape',round_shape)
                expect(page.locator('.ws-ai-trigger')).to_have_css('corner-shape',round_shape)
                expect(page.locator('.workspace-brand-mark')).to_have_css('corner-shape',round_shape)
            page.screenshot(path=str(tmp_path/'squircle-settings-desktop.png'),full_page=True)
            expect(health.get_by_text('schema=',exact=False)).to_be_hidden()
            expect(health.get_by_text('foreign_keys',exact=False)).to_be_hidden()
            expect(health.get_by_text('no worker heartbeat',exact=False)).to_be_hidden()
            expect(health.locator('details')).not_to_have_attribute('open','')
            health.get_by_text('Workspace details and diagnostics',exact=True).click()
            expect(health.get_by_text('Not running',exact=True)).to_be_visible()
            expect(health.get_by_text('schema=',exact=False)).to_be_visible()
            expect(health.get_by_text('foreign_keys',exact=False)).to_be_visible()
            expect(health.get_by_text('no worker heartbeat',exact=False)).to_be_visible()
            health.get_by_text('Workspace details and diagnostics',exact=True).click()
            expect(health.get_by_text('schema=',exact=False)).to_be_hidden()
            expect(page.locator('.workspace-sidebar')).to_have_css('width','72px')
            page.get_by_role('button',name='Expand sidebar').click()
            expect(page.locator('.workspace-sidebar')).to_have_css('width','256px')
            page.evaluate("localStorage.setItem('vsph.sidebar.collapsed','false')")
            page.reload()
            expect(page.locator('.workspace-sidebar')).to_have_css('width','72px')
            page.set_viewport_size({'width':390,'height':844})
            expect(page.locator('.workspace-shell')).to_have_attribute('data-sidebar','collapsed')
            expect(page.get_by_role('navigation',name='Workspace navigation')).to_be_hidden()
            page.get_by_role('button',name='Open workspace menu').click()
            expect(page.get_by_role('button',name='Workspace Settings')).to_be_visible()
            expect(page.get_by_role('button',name='Workspace Discover')).to_be_visible()
            page.get_by_role('button',name='Workspace Settings').click()
            expect(page.get_by_role('button',name='Open workspace menu')).to_have_attribute('aria-expanded','false')
            expect(health.get_by_text('Needs setup',exact=True)).to_be_visible()
            # Verify configured and failed checks through the actual frontend response parser.
            page.route('**/api/operations/health',lambda route:route.fulfill(json={
                'status':'warn','checked_at':'2026-12-23T00:00:00+00:00',
                'checks':[
                    {'name':'database','status':'fail','detail':'schema mismatch; foreign key errors'},
                    {'name':'worker','status':'warn','detail':'worker heartbeat stale; readiness unverified'},
                    {'name':'provider','status':'warn','detail':'provider configured; model previously listed; live connectivity unverified'},
                ]
            }))
            health.get_by_role('button',name='Recheck status').click()
            expect(health.get_by_text('Configured',exact=True)).to_be_visible()
            expect(health.get_by_text('Needs attention',exact=True).first).to_be_visible()
            expect(health.get_by_text('Needs attention',exact=True).last).to_be_hidden()
            backup=page.get_by_role('region',name='Backup and restore')
            expect(backup.get_by_label('Backup directory')).to_be_hidden()
            backup.get_by_text('Backup and restore',exact=True).click()
            expect(backup.get_by_label('Backup directory')).to_be_visible()
            backup.get_by_text('Backup and restore',exact=True).click()
            expect(backup.get_by_label('Backup directory')).to_be_hidden()
            expect(health.get_by_text('schema mismatch',exact=False)).to_be_hidden()
            expect(health.get_by_text('worker heartbeat stale',exact=False)).to_be_hidden()
            # Motion is scoped to actual state changes; reduced-motion keeps the same controls usable.
            menu=page.locator('.workspace-menu-toggle')
            nav=page.get_by_role('navigation',name='Workspace navigation')
            expect(menu.locator('svg')).to_have_css('transition-duration','0.16s')
            menu.click()
            expect(nav).to_have_css('animation-name','workspace-menu-enter')
            menu.press('Escape')
            expect(menu).to_be_focused()
            expect(nav).to_be_hidden()
            save=page.get_by_role('button',name='Save API key',exact=True)
            assert '0.15s' in save.evaluate("el=>getComputedStyle(el).transitionDuration")
            page.emulate_media(reduced_motion='reduce')
            expect(menu.locator('svg')).to_have_css('transition-duration','0s')
            menu.click()
            expect(nav).to_have_css('animation-name','none')
            menu.press('Escape')
            ask=page.get_by_role('button',name='Ask AI',exact=True)
            ask.click()
            drawer=page.get_by_role('dialog',name='Ask AI assistant')
            expect(drawer).to_have_css('transition-duration','0s')
            page.keyboard.press('Escape')
            expect(ask).to_be_focused()
            page.screenshot(path=str(tmp_path/'squircle-settings-mobile.png'),full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors
        finally:
            browser.close()
