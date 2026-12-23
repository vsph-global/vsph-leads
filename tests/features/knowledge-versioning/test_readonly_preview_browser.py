"""Populated Knowledge and Settings read-only routes never use real workspace data or APIs."""
import os
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

@pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(),reason='Build frontend first')
def test_populated_knowledge_and_settings_preview_is_readonly(tmp_path):
    db=tmp_path/'preview.sqlite3'
    initialize(db)
    base='http://127.0.0.1:8765'
    with TestClient(create_app(db,8765),base_url=base) as api, sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page=browser.new_page(viewport={'width':1440,'height':900},reduced_motion='reduce')
            unwanted=[]; errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def dispatch(route):
                req=route.request
                if not req.url.startswith(base+'/'):
                    unwanted.append(req.url);route.abort();return
                url=urlsplit(req.url)
                if url.path.startswith('/api/') or req.method not in ('GET','HEAD'):
                    unwanted.append(req.method+' '+url.path);route.abort();return
                resp=api.request(req.method,url.path+('?' + url.query if url.query else ''),content=req.post_data_buffer)
                route.fulfill(status=resp.status_code,body=resp.content,content_type=resp.headers.get('content-type','application/octet-stream'))
            page.route('**/*',dispatch)
            page.goto(base+'/preview?view=knowledge')
            marker=page.get_by_text('Fictional data · read-only · not your workspace',exact=True)
            expect(marker).to_be_visible()
            knowledge=page.get_by_role('region',name='Knowledge versioning')
            expect(knowledge.get_by_text('Read-only examples.',exact=True)).to_be_visible()
            names=[('Service catalog','Website redesign'),('Exclusion rules','Permanently closed businesses'),('Targeting rules','Healthcare clinics'),('Qualification rules','example-v2')]
            for name,sample in names:
                knowledge.get_by_role('button',name=name,exact=True).click()
                expect(knowledge.get_by_role('heading',name='Current version v2',exact=True)).to_be_visible()
                expect(knowledge.get_by_role('heading',name='Saved draft v3',exact=True)).to_be_visible()
                expect(knowledge.get_by_text(sample,exact=True).first).to_be_visible()
                expect(knowledge.get_by_role('button',name='Review draft v3')).to_be_disabled()
                expect(knowledge.get_by_role('button',name='Edit as new draft')).to_be_disabled()
                expect(knowledge.get_by_role('button',name='Edit as new version')).to_be_disabled()
                knowledge.get_by_text('Previous versions (1)',exact=True).click()
                expect(knowledge.get_by_text('v1 · Superseded',exact=False)).to_be_visible()
                knowledge.get_by_text('Previous versions (1)',exact=True).click()
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(tmp_path/'knowledge-preview-desktop.png'),full_page=True)
            page.get_by_role('button',name='Workspace Settings').click()
            expect(marker).to_be_visible()
            assert urlsplit(page.url).path=='/preview' and 'view=settings' in page.url
            settings=page.get_by_role('region',name='AI connection')
            expect(settings.get_by_text('Example saved key status.',exact=True)).to_be_visible()
            expect(settings.locator('.provider-summary')).to_contain_text('OpenRouter')
            expect(settings.locator('.provider-summary')).to_contain_text('example/research-model')
            expect(settings.get_by_label('Model',exact=True)).to_have_count(0)
            expect(settings.get_by_role('button',name='Test connection')).to_be_disabled()
            page.screenshot(path=str(tmp_path/'settings-preview-summary-desktop.png'),full_page=True)
            settings.get_by_role('button',name='Inspect connection').click()
            settings.get_by_text('Manage connection',exact=True).click()
            expect(settings.get_by_label('API key',exact=True)).to_have_count(0)
            expect(settings.get_by_label('Model',exact=True)).to_have_value('example/research-model')
            for name in ('Replace API key','Remove key','Disconnect provider','Discover models','Save model','Test connection'):
                expect(settings.get_by_role('button',name=name,exact=True)).to_be_disabled()
            settings.get_by_text('Advanced',exact=True).click()
            expect(settings.get_by_role('button',name='Save tool calling')).to_be_disabled()
            settings.get_by_text('Advanced',exact=True).click()
            settings.get_by_label('Search models').fill('fast')
            expect(settings.locator('option[value="example/fast-model"]')).to_have_count(1)
            settings.get_by_label('Provider',exact=True).select_option('groq')
            expect(settings.get_by_role('button',name='Use saved provider')).to_be_disabled()
            expect(settings.get_by_label('API key',exact=True)).to_have_count(0)
            expect(settings.get_by_text('Example profile would need a key.',exact=False)).to_be_visible()
            settings.get_by_label('Provider',exact=True).select_option('openrouter')
            health=page.get_by_role('region',name='System health')
            expect(health.get_by_text('Ready',exact=True)).to_be_visible()
            expect(health.get_by_text('Configured',exact=True)).to_be_visible()
            expect(health.get_by_role('button',name='Recheck status')).to_be_disabled()
            backup=page.get_by_role('region',name='Backup and restore')
            expect(backup.get_by_label('Backup directory')).to_be_hidden()
            backup.get_by_text('Backup and restore',exact=True).click()
            expect(backup.get_by_label('Backup directory')).to_have_value('example/backups')
            expect(backup.get_by_label('Restore from')).to_be_disabled()
            expect(backup.get_by_role('button',name='Backup now')).to_be_disabled()
            expect(backup.get_by_role('button',name='Validate and stage restore')).to_be_disabled()
            backup.get_by_text('Backup and restore',exact=True).click()
            settings.get_by_role('button',name='Done',exact=True).click()
            expect(settings.get_by_role('button',name='Inspect connection')).to_be_focused()
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(tmp_path/'settings-preview-desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            page.goto(base+'/preview?view=settings')
            expect(settings.get_by_text('Example saved key status.',exact=True)).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(tmp_path/'settings-preview-mobile.png'),full_page=True)
            page.goto(base+'/preview?view=knowledge')
            category=knowledge.get_by_role('combobox',name='Knowledge category')
            category.select_option('qualification_rules')
            expect(knowledge.get_by_text('example-v2',exact=True)).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(tmp_path/'knowledge-preview-mobile.png'),full_page=True)
            assert not unwanted and not errors
            assert page.evaluate('localStorage.length===0&&sessionStorage.length===0')
        finally:
            browser.close()
