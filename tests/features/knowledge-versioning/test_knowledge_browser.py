"""Round trip real category-specific proposals in isolated SQLite, without providers."""
import os
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from vsph_leads.app import create_app
import pytest
from playwright.sync_api import expect, sync_playwright

from vsph_leads.db import ROOT, initialize


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_knowledge_retry_drafts_and_scoped_approval(tmp_path):
    db = tmp_path / 'knowledge.db'
    initialize(db)
    # Real ASGI endpoints, UI assets and SQLite; intercept browser networking so
    # this regression needs no listening port, external credentials or providers.
    base = 'http://127.0.0.1:8765'
    with TestClient(create_app(db,8765), base_url=base) as api:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width':390, 'height':844})
                errors, writes = [], []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda r: writes.append(r.url) if r.method == 'POST' else None)
                def dispatch(route):
                    request = route.request
                    if not request.url.startswith(base+'/'):
                        route.abort()
                        return
                    url = urlsplit(request.url)
                    path = url.path + ('?' + url.query if url.query else '')
                    headers = {k:v for k,v in request.all_headers().items() if k in ('content-type','origin','x-csrf-token','sec-fetch-site')}
                    response = api.request(request.method, path, headers=headers, content=request.post_data_buffer)
                    route.fulfill(status=response.status_code,body=response.content,content_type=response.headers.get('content-type','application/octet-stream'))

                page.route('**/*', dispatch)
                page.route('**/api/knowledge/service_catalog?*',lambda r:r.fulfill(status=503), times=1)
                page.goto(base+'/?view=knowledge')
                k = page.get_by_role('region', name='Knowledge versioning')
                # A short page must not stretch the mobile navigation row; content should retain a real inset.
                assert page.locator('.workspace-topbar').bounding_box()['y'] < 70
                assert k.locator('.kn-panel').bounding_box()['x'] >= 12
                k.get_by_role('button', name='Retry knowledge versions').click()
                first = k.get_by_role('button', name='Propose first version')
                expect(first).to_have_count(1)
                expect(k.get_by_text('undefined', exact=False)).to_have_count(0)
                first.click()
                service_id = k.get_by_label('Service ID', exact=True)
                expect(service_id).to_be_focused()
                service_id.fill('web')
                k.get_by_label('Service name', exact=True).fill('Site audit')
                category = k.get_by_role('combobox', name='Knowledge category')
                category.select_option('targeting_rules')
                first.click()
                k.get_by_label('Sector', exact=True).fill('Retail')
                k.get_by_role('button',name='Propose version', exact=True).click()
                k.get_by_role('button',name='Review proposal v1').click()
                expect(k.get_by_label('Reason (optional)')).to_be_focused()
                category.select_option('service_catalog')
                expect(service_id).to_have_value('web')
                expect(k.get_by_label('Service name', exact=True)).to_have_value('Site audit')
                expect(k.get_by_role('button',name='Approve v1')).to_have_count(0)
                k.get_by_role('button',name='Propose version', exact=True).click()
                expect(k.get_by_role('heading',name='Pending version v1')).to_be_visible()
                saved = api.get('/api/knowledge/service_catalog/1').json()
                assert saved['content'] == {'services':[{'id':'web','name':'Site audit'}]}
                category.select_option('targeting_rules')
                expect(k.get_by_role('button',name='Approve v1')).to_have_count(0)
                k.get_by_role('button',name='Review proposal v1').click()
                k.get_by_role('button',name='Approve v1').click()
                expect(k.get_by_role('heading',name='Approved version v1')).to_be_visible()
                assert api.get('/api/knowledge/targeting_rules/1').json()['approval_status']=='approved'
                assert api.get('/api/knowledge/service_catalog/1').json()['approval_status']=='pending'
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert k.locator('.kn-panel').bounding_box()['width'] > 240
                category.select_option('exclusion_rules')
                first.click()
                for field,value in [('Rule ID','old'),('Pattern','*.example.test'),('Reason','Fixture')]:
                    k.get_by_label(field,exact=True).fill(value)
                k.get_by_role('button',name='Propose version',exact=True).click()
                expect(k.get_by_role('heading',name='Pending version v1')).to_be_visible()
                assert api.get('/api/knowledge/exclusion_rules/1').json()['content']=={'rules':[{'id':'old','pattern':'*.example.test','reason':'Fixture'}]}
                page.set_viewport_size({'width':1280,'height':800})
                k.get_by_role('button',name='Qualification rules',exact=True).click()
                first.click()
                k.get_by_label('Rubric version').fill('new-rubric')
                submit=k.get_by_role('button',name='Propose version',exact=True)
                expect(submit).to_be_disabled()
                for field,value in [('Improvement need','30'),('Service fit','30'),('Commercial potential','20'),('Contact availability','10'),('Evidence quality','10')]:
                    k.get_by_label(field,exact=True).fill(value)
                submit.click()
                expect(k.get_by_role('heading',name='Pending version v1')).to_be_visible()
                assert api.get('/api/knowledge/qualification_rules/1').json()['content_schema']=='qualification-rules-v1'
                assert sum('/approve' in path for path in writes)==1
                # Supersede the approved targeting version without changing historical content.
                k.get_by_role('button',name='Targeting rules',exact=True).click()
                k.get_by_role('button',name='Propose new version').click()
                k.get_by_label('Sector',exact=True).fill('Healthcare')
                k.get_by_role('button',name='Propose version',exact=True).click()
                k.get_by_role('button',name='Review proposal v2').click()
                k.get_by_role('button',name='Approve v2').click()
                expect(k.get_by_role('heading',name='Approved version v2')).to_be_visible()
                assert api.get('/api/knowledge/targeting_rules/1').json()['approval_status']=='superseded'
                assert api.get('/api/knowledge/targeting_rules/2').json()['content']=={'sectors':['Healthcare']}
                k.get_by_role('button',name='Service catalog',exact=True).click()
                k.get_by_role('button',name='Edit as new proposal').click()
                k.get_by_label('Service name',exact=True).fill('Accessibility audit')
                k.get_by_role('button',name='Save and apply').click()
                expect(k.get_by_role('heading',name='Approved version v2')).to_be_visible()
                assert api.get('/api/knowledge/service_catalog/2').json()['content']=={'services':[{'id':'web','name':'Accessibility audit'}]}
                assert not errors
            finally:
                browser.close()
