"""Local assistant end-to-end with real ASGI service and isolated seeded SQLite."""
import os
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT
from test_assistant import seed, headers, ASTER_ID, BASE


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_assistant_scope_draft_and_compare(tmp_path):
    db=seed(tmp_path)
    with TestClient(create_app(db),base_url=BASE) as api:
        assert api.post('/api/companies/import',json={'business_name':'Bracket Works (fictional)','website_url':'https://bracket.example.test/'},headers=headers(api)).status_code==200
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page=browser.new_page(viewport={'width':390,'height':844})
                errors=[]
                requests=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                def dispatch(route):
                    req=route.request
                    if not req.url.startswith(BASE+'/'):
                        route.abort()
                        pytest.fail('Unexpected external browser request')
                    url=urlsplit(req.url)
                    path=url.path+('?' + url.query if url.query else '')
                    hdrs={k:v for k,v in req.all_headers().items() if k in ('content-type','origin','x-csrf-token','sec-fetch-site')}
                    response=api.request(req.method,path,headers=hdrs,content=req.post_data_buffer)
                    if req.method=='POST':
                        requests.append(path)
                    route.fulfill(status=response.status_code,body=response.content,content_type=response.headers.get('content-type','application/octet-stream'))
                page.route('**/*',dispatch)
                page.goto(BASE+'/?view=campaigns')
                expect(page.get_by_role('heading',name='Overview',level=1)).to_be_visible()
                expect(page.get_by_role('button',name='Workspace Campaigns')).to_have_count(0)
                button=page.get_by_role('button',name='Ask AI',exact=True)
                button.click()
                drawer=page.get_by_role('dialog',name='Ask AI assistant')
                expect(drawer).to_be_visible()
                expect(drawer.get_by_role('button',name='Close Ask AI')).to_be_focused()
                find=drawer.get_by_label('Find stored businesses')
                find.fill('Aster')
                drawer.get_by_role('button',name='Find',exact=True).click()
                drawer.get_by_role('button',name='Aster',exact=False).click()
                drawer.get_by_role('button',name='Summarize recorded evidence').click()
                expect(drawer.get_by_text('Recorded website audit count:',exact=False)).to_be_visible()
                expect(drawer.get_by_text('Local record summary')).to_be_visible()
                page.keyboard.press('Escape')
                expect(button).to_be_focused()
                page.goto(BASE+'/?view=discover&q=forge&company='+ASTER_ID+'&section=Overview')
                page.get_by_role('button',name='Ask AI',exact=True).click()
                drawer.get_by_role('button',name='Compare businesses').click()
                find.fill('Bracket')
                drawer.get_by_role('button',name='Find',exact=True).click()
                drawer.get_by_role('button',name='Bracket Works (fictional)',exact=True).click()
                drawer.get_by_label('Assistant question').fill('Compare these two companies')
                drawer.get_by_role('button',name='Send',exact=True).click()
                expect(drawer.get_by_text('Compared stored identity',exact=False)).to_be_visible()
                drawer.get_by_role('button',name='Draft a plan').click()
                drawer.get_by_label('Assistant question').fill('Draft contact research')
                drawer.get_by_role('button',name='Send',exact=True).click()
                expect(drawer.get_by_text('Contact research draft')).to_be_visible()
                drawer.get_by_role('button',name='Open research plan').click()
                expect(drawer).not_to_be_visible()
                expect(page.get_by_text('Contact research',exact=True).first).to_be_visible()
                assert requests and all(path=='/api/assistant/turn' for path in requests)
                assert not errors
            finally:
                browser.close()
