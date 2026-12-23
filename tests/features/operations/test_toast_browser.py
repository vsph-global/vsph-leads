"""Actual operator notifications: pending outcome, failure, success, real action, focus and dismissal."""
import os
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize


@pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_operator_notifications(tmp_path):
    db=tmp_path/'toast.sqlite3'
    initialize(db)
    base='http://127.0.0.1:8765'
    key='synthetic-test-key-not-an-api-credential'
    with TestClient(create_app(db,8765),base_url=base) as api, sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page=b.new_page(viewport={'width':390,'height':844},reduced_motion='reduce')
            external=[]
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def dispatch(route):
                req=route.request
                if not req.url.startswith(base+'/'):
                    external.append(req.url);route.abort();return
                url=urlsplit(req.url)
                path=url.path+('?' + url.query if url.query else '')
                headers={k:v for k,v in req.all_headers().items() if k in ('content-type','origin','sec-fetch-site','x-csrf-token')}
                response=api.request(req.method,path,headers=headers,content=req.post_data_buffer)
                route.fulfill(status=response.status_code,body=response.content,content_type=response.headers.get('content-type','application/octet-stream'))
            page.route('**/*',dispatch)
            page.goto(base+'/?view=settings')
            settings=page.get_by_role('region',name='Model provider settings')
            settings.get_by_label('Provider',exact=True).select_option('groq')
            remember=settings.get_by_role('checkbox',name='Remember key on this device')
            if remember.count():
                remember.uncheck()
            # Simulate a real failing save response; do not claim a success.
            page.route('**/api/provider-settings/credential',lambda r:r.fulfill(status=503),times=1)
            settings.get_by_label('API key',exact=True).fill(key)
            settings.get_by_role('button',name='Save API key').click()
            region=page.get_by_role('region',name='Notifications')
            failure=region.locator('.app-toast[data-tone=error]')
            expect(failure.get_by_text('Key not saved',exact=True)).to_be_visible()
            expect(settings.get_by_role('alert').first).to_be_visible()
            expect(region.locator('.app-toast[data-tone=success]')).to_have_count(0)
            failure.get_by_role('button',name='Dismiss notification: Key not saved').click()
            expect(region).to_have_count(0)
            # A real local save succeeds; the notification action focuses the actual model control.
            settings.get_by_label('API key',exact=True).fill(key)
            settings.get_by_role('button',name='Save API key').click()
            success=region.locator('.app-toast[data-tone=success]')
            expect(success.get_by_text('API key saved',exact=True)).to_be_visible()
            expect(success).to_have_css('animation-name','none')
            expect(success.get_by_role('button',name='Choose model',exact=True)).to_be_visible()
            success.get_by_role('button',name='Choose model',exact=True).click()
            expect(settings.get_by_label('Model ID',exact=True)).to_be_focused()
            settings.get_by_label('Model ID',exact=True).fill('fixture-model')
            settings.get_by_role('button',name='Save model').click()
            expect(success.get_by_text('Model saved',exact=True)).to_be_visible()
            dismiss=success.get_by_role('button',name='Dismiss notification: Model saved')
            dismiss.focus()
            page.wait_for_timeout(4700)
            expect(dismiss).to_be_focused()
            expect(success).to_be_visible()
            dismiss.press('Enter')
            expect(region).to_have_count(0)
            assert key not in page.locator('body').inner_text()
            assert not external and not errors
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        finally:
            b.close()
