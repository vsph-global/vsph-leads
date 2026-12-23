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
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                expect(page.get_by_role('button',name='Review opportunities, 1 in this snapshot')).to_be_visible()
                expect(page.get_by_text('Evidence coverage',exact=True)).to_have_count(1)
                expect(page.locator('.ov-review-disclosure')).not_to_have_attribute('open','')
                expect(page.get_by_role('heading',name='Opportunity intelligence')).to_be_visible()
                expect(page.get_by_role('button',name='Inspect details: '+company['business_name'],exact=True)).to_be_visible()
                expect(page.locator('.ov-header')).to_have_css('position','relative')
                expect(page.get_by_text('3 ended',exact=True)).to_be_visible()
                page.screenshot(path=str(tmp_path/'overview-desktop.png'),full_page=True)
                expect(page.get_by_text('Total stored businesses',exact=True)).to_be_visible()
                expect(page.locator('.overview-business-count')).to_have_text('2')
                expect(page.get_by_role('button',name='30 days',exact=True)).to_have_attribute('aria-pressed','true')
                page.get_by_role('button',name='30 days',exact=True).click()
                expect(page.get_by_role('button',name='30 days',exact=True)).to_have_attribute('aria-pressed','true')
                slider = page.get_by_role('slider',name='Inspect discovery activity')
                expect(slider).to_have_attribute('aria-valuemax','29')
                slider.focus()
                slider.press('Home')
                expect(slider).to_have_attribute('aria-valuenow','0')
                page.get_by_role('button',name='7 days',exact=True).click()
                expect(page.get_by_role('slider',name='Inspect discovery activity')).to_have_attribute('aria-valuemax','6')
                page.get_by_role('button',name='Audit attempts',exact=True).click()
                expect(page.get_by_role('slider',name='Inspect audit activity')).to_have_attribute('aria-valuemax','6')
                page.get_by_role('button',name='Discovery',exact=True).click()
                expect(page.get_by_role('img',name='1 of 2 businesses with captured audit evidence')).to_be_visible()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','72px')
                page.get_by_role('button',name='Expand sidebar').click()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','256px')
                expect(page.locator('.workspace-brand-full')).to_be_visible()
                expect(page.locator('.workspace-brand-full')).to_have_css('width','116px')
                # Four workspaces; Ask AI is a global header drawer, not a destination.
                expect(page.locator('.workspace-nav svg[data-icon]')).to_have_count(4)
                expect(page.get_by_role('button',name='Ask AI')).to_be_visible()
                expect(page.get_by_role('button',name='Workspace Assistant')).to_have_count(0)
                expect(page.get_by_role('button',name='Workspace Campaigns')).to_have_count(0)
                expect(page.locator('.workspace-toggle svg[data-icon=collapse]')).to_be_visible()
                expect(page.locator('.workspace-brand-mark')).to_be_hidden()
                expect(page.locator('.workspace-brand-full')).to_have_js_property('complete', True)
                assert page.locator('.workspace-brand-full').evaluate('(img) => img.naturalWidth > 0')
                page.get_by_role('button',name='Collapse sidebar').click()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','72px')
                expect(page.locator('.workspace-brand-mark')).to_be_visible()
                expect(page.locator('.workspace-brand-mark')).to_have_css('width','28px')
                expect(page.locator('.workspace-toggle svg[data-icon=expand]')).to_be_visible()
                expect(page.locator('.workspace-brand-full')).to_be_hidden()
                expect(page.locator('.workspace-brand-mark')).to_have_js_property('complete', True)
                assert page.locator('.workspace-brand-mark').evaluate('(img) => img.naturalWidth > 0')
                expect(page.get_by_role('button',name='Expand sidebar')).to_have_attribute('aria-expanded','false')
                expect(page.get_by_role('button',name='Workspace Discover')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.get_by_role('button',name='Expand sidebar').click()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','256px')
                page.evaluate("localStorage.setItem('vsph.sidebar.collapsed','false')")
                page.reload()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','72px')
                page.get_by_role('button',name='Expand sidebar').click()
                expect(page.locator('.workspace-sidebar')).to_have_css('width','256px')
                for width,height in ((1280,720),(768,900),(375,812),(320,640)):
                    page.set_viewport_size({'width':width,'height':height})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                    expect(page.get_by_role('button',name='Open Discover')).to_be_visible()
                    page.screenshot(path=str(tmp_path/f'overview-{width}.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                page.screenshot(path=str(tmp_path/'overview-narrow.png'),full_page=True)
                page.emulate_media(reduced_motion='reduce')
                assert page.locator('.ov-refresh').evaluate("(el) => getComputedStyle(el).transitionDuration") == '0s'
                page.emulate_media(reduced_motion='no-preference')
                page.get_by_role('region',name='Opportunity intelligence table').get_by_role('button',name=company['business_name'],exact=True).click()
                detail = page.get_by_role('region',name='Business detail')
                expect(detail.get_by_role('group',name='Dossier section').get_by_role('button',name='Overview',exact=True)).to_have_attribute('aria-pressed','true')
                expect(detail.get_by_role('region',name='Intelligence snapshot')).to_be_visible()
                page.go_back()
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                page.get_by_role('button',name='Review opportunities',exact=False).click()
                expect(page.get_by_role('heading',name='Opportunity intelligence')).to_be_focused()
                page.get_by_role('button',name='Inspect details: '+company['business_name'],exact=True).click()
                page.get_by_role('button',name='Inspect opportunity: '+company['business_name'],exact=True).click()
                detail = page.get_by_role('region',name='Business detail')
                expect(detail.get_by_role('button',name='Opportunity',exact=True)).to_have_attribute('aria-pressed','true')
                page.go_back()
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                for rid, section, monitor in runs:
                    page.locator('.overview-diagnostics > summary').click()
                    page.get_by_role('button',name='Open run '+rid,exact=True).click()
                    expect(detail.get_by_role('button',name=section,exact=True)).to_have_attribute('aria-pressed','true')
                    expect(detail.get_by_role('heading',name=monitor)).to_be_visible()
                    expect(detail.get_by_text('Run '+rid,exact=True)).to_be_visible()
                    page.go_back()
                    expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                # A foreign/missing run is never silently replaced by another run.
                page.goto(BASE+f'/?company={cid}&section=Audit&run=missing-run')
                expect(detail.get_by_text('Saved drafts and runs could not be loaded or validated.')).to_be_visible()
                expect(detail.get_by_role('heading',name='Monitor selected run')).to_have_count(0)
                page.goto(BASE+f"/?company={other['id']}&section=Audit&run={runs[0][0]}")
                expect(detail.get_by_text('Saved drafts and runs could not be loaded or validated.')).to_be_visible()
                expect(detail.get_by_role('heading',name='Monitor selected run')).to_have_count(0)
                page.goto(BASE+'/?view=overview&q=forge')
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                page.route('**/api/overview',lambda route:route.fulfill(status=503,body='unavailable'))
                page.get_by_role('button',name='Refresh',exact=True).click()
                expect(page.get_by_role('heading',name='Refresh failed')).to_be_visible()
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                page.unroute('**/api/overview')
                page.route('**/api/overview',lambda route:route.fulfill(status=200,json={'metrics':{}}))
                page.get_by_role('button',name='Retry',exact=True).click()
                expect(page.get_by_role('heading',name='Refresh failed')).to_be_visible()
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                page.unroute('**/api/overview')
                page.get_by_role('button',name='Retry',exact=True).click()
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                for destination in ('Knowledge','Settings','Overview'):
                    page.get_by_role('button',name='Open workspace menu').click()
                    link = page.get_by_role('button',name='Workspace '+destination,include_hidden=True)
                    link.click()
                    expect(link).to_have_attribute('aria-current','page')
                    expect(page.get_by_role('heading',name=destination,level=1,exact=True)).to_be_visible()
                    if destination=='Overview':
                        expect(page.locator('.workspace-topbar')).to_have_count(0)
                    if destination!='Overview':
                        expect(page.locator('.workspace-topbar strong')).to_have_text(destination)
                    expect(page.get_by_role('button',name='Ask AI')).to_be_visible()
                page.get_by_role('button',name='Open workspace menu').click()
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
                page.goto(base+'/')
                expect(page.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
                expect(page.get_by_role('heading',name='Find your first business')).to_be_visible()
                expect(page.locator('.overview-business-count')).to_have_text('0')
                expect(page.get_by_role('region',name='Business metrics')).to_be_visible()
                expect(page.get_by_role('slider')).to_have_count(0)
                expect(page.locator('.ov-report-grid')).to_have_count(0)
                expect(page.locator('.overview-diagnostics')).to_have_count(0)
                expect(page.get_by_role('button',name='Open Discover',exact=True)).to_have_count(1)
                expect(page.get_by_text('Evidence coverage',exact=True)).to_have_count(0)
                expect(page.get_by_text('Pending review',exact=True)).to_have_count(0)
                expect(page.locator('.ov-footer')).to_have_count(0)
                expect(page.get_by_text('Recorded / synthetic data',exact=True)).to_have_count(0)
                expect(page.locator('.workspace-sidebar-foot')).to_have_count(0)
                expect(page.locator('.ov-discovery-diagram')).to_be_visible()
                menu = page.get_by_role('button',name='Open workspace menu')
                expect(menu).to_have_attribute('aria-expanded','false')
                expect(page.get_by_role('navigation',name='Workspace navigation')).to_be_hidden()
                menu.click()
                expect(page.get_by_role('navigation',name='Workspace navigation').get_by_role('button')).to_have_count(4)
                page.get_by_role('button',name='Workspace Overview').press('Escape')
                expect(menu).to_be_focused()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path/'overview-empty.png'),full_page=True)
                page.get_by_role('button',name='Open Discover',exact=True).click()
                expect(page.get_by_role('heading',name='Discover',exact=True)).to_be_visible()
                page.go_back()
                expect(page.get_by_role('heading',name='Find your first business')).to_be_visible()
                requests = []
                page.on('request',lambda request: requests.append(request.url) if '/api/' in request.url else None)
                page.goto(base+'/preview')
                expect(page.get_by_text('Fictional data · read-only · not your workspace')).to_be_visible()
                expect(page.locator('.overview-business-count')).to_have_text('6')
                # Ask AI demonstrates only the same local fictional records.
                page.get_by_role('button',name='Ask AI',exact=True).click()
                drawer=page.get_by_role('dialog',name='Ask AI assistant')
                expect(drawer.get_by_text('Fictional example · read-only',exact=True)).to_be_visible()
                expect(drawer.get_by_text('Example record summary',exact=True)).to_be_visible()
                expect(drawer.get_by_role('textbox',name='Assistant question')).to_be_disabled()
                expect(drawer.get_by_role('button',name='Send',exact=True)).to_be_disabled()
                expect(drawer.get_by_role('button',name='Harborlight Software',exact=True)).to_be_visible()
                drawer.get_by_role('button',name='Close Ask AI').click()
                assert not requests
                geometry={}
                for w,h in ((1440,900),(390,844)):
                    page.set_viewport_size({'width':w,'height':h})
                    page.evaluate('window.scrollTo(0,0)')
                    geometry[str(w)]=page.evaluate('''() => {
                        const y = sel => Math.round(document.querySelector(sel).getBoundingClientRect().top);
                        return {actions:y('.ov-review-shortcuts'),queue:y('.ov-unified'),firstRow:y('.ov-unified tbody tr'),chart:y('.ov-trend')};
                    }''')
                    assert 0 <= geometry[str(w)]['actions'] < geometry[str(w)]['firstRow'] < h
                    assert geometry[str(w)]['firstRow'] < geometry[str(w)]['chart']
                    harborlight=page.locator('.ov-unified tbody tr').filter(has_text='Harborlight Software')
                    if w>=1000:
                        marker=harborlight.locator('.ov-interval-track [data-exact=true]')
                        assert marker.bounding_box()['width']>=5
                    else:
                        expect(harborlight.locator('.ov-phone-assessment')).to_be_visible()
                        expect(harborlight.locator('.ov-phone-assessment')).to_contain_text('86–86')
                        expect(harborlight.locator('.ov-phone-row-state')).to_contain_text('Approved')
                    expect(page.locator('.ov-axis span')).to_have_text(['1','0'])
                    page.screenshot(path=str(tmp_path/f'overview-after-{w}.png'))
                (tmp_path/'overview-after-geometry.json').write_text(json.dumps(geometry))
                expect(page.get_by_role('slider',name='Inspect discovery activity')).to_be_visible()
                page.get_by_role('button',name='30 days',exact=True).click()
                expect(page.get_by_role('slider',name='Inspect discovery activity')).to_have_attribute('aria-valuemax','29')
                expect(page.get_by_role('heading',name='Opportunity intelligence')).to_be_visible()
                # Each shortcut reflects what its destination can actually show; the KPI is workspace-wide.
                expect(page.locator('.ov-kpi').filter(has_text='Pending review')).to_contain_text('3')
                expect(page.get_by_role('button',name='Investigate evidence gaps, 2 in this snapshot')).to_be_visible()
                expect(page.get_by_role('button',name='Inspect failed research, 1 in this snapshot')).to_be_visible()
                page.get_by_role('button',name='Review opportunities, 3 in this snapshot').click()
                expect(page.get_by_role('heading',name='Opportunity intelligence')).to_be_focused()
                expect(page.get_by_text('3 of 6 available records',exact=True)).to_be_visible()
                ledger=page.get_by_role('region',name='Opportunity intelligence table')
                assert ledger.evaluate('(el) => el.scrollWidth <= el.clientWidth + 1')
                inspect=ledger.get_by_role('button',name='Inspect details: Cedar & Vale Dental')
                assert inspect.bounding_box()['x']+inspect.bounding_box()['width'] <= page.viewport_size['width']
                assert page.locator('.ov-unified').bounding_box()['y'] < page.locator('.ov-trend').bounding_box()['y']
                page.locator('.ov-review-disclosure > summary').click()
                expect(page.get_by_text('6 stored opportunities · all time',exact=True)).to_be_visible()
                page.locator('.ov-review-disclosure > summary').click()
                page.get_by_role('button',name='Inspect details: Cedar & Vale Dental',exact=True).click()
                expect(page.locator('.ov-inline-inspector')).to_be_visible()
                page.get_by_role('button',name='Open evidence',exact=True).click()
                expect(page.get_by_role('heading',name='Discover',exact=True)).to_be_visible()
                expect(page.get_by_role('heading',name='Cedar & Vale Dental',exact=True)).to_be_visible()
                expect(page.get_by_role('heading',name='Source evidence',exact=True)).to_be_visible()
                assert not requests
                page.go_back()
                expect(page.get_by_role('heading',name='Overview',exact=True)).to_be_visible()
                assert not requests
                for width,height in ((1440,900),(1280,720),(768,900),(390,844),(320,640)):
                    page.set_viewport_size({'width':width,'height':height})
                    page.evaluate('window.scrollTo(0,0)')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                    page.screenshot(path=str(tmp_path/f'overview-fictional-preview-{width}.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':900})
                page.evaluate('window.scrollTo(0,0)')
                for scenario, expected in (
                    ('empty','Find your first business'), ('large','100,000'),
                    ('error','Overview unavailable'), ('loading','Loading overview…'),
                    ('partial','Historical activity unavailable.'), ('stale','Refresh failed'),
                    ('long-names','Opportunity intelligence'),
                ):
                    page.goto(base+'/preview?scenario='+scenario)
                    expect(page.get_by_text(expected,exact=True)).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), scenario
                    page.screenshot(path=str(tmp_path/f'overview-scenario-{scenario}.png'),full_page=True)
                page.goto(base+'/preview')
                page.set_viewport_size({'width':1280,'height':720})
                def expect_glide(group_name, label):
                    group = page.get_by_role('group',name=group_name,exact=True)
                    expect(group.get_by_role('button',name=label,exact=True)).to_have_attribute('aria-pressed','true')
                    page.wait_for_function("""name => {
                        const group = document.querySelector('.ov-gliding-filter[aria-label="'+name+'"]');
                        if (!group) return false;
                        const indicator = group.querySelector('.ov-filter-indicator').getBoundingClientRect();
                        const active = group.querySelector('[aria-pressed=true]').getBoundingClientRect();
                        return Math.abs(indicator.x-active.x)<1.5 && Math.abs(indicator.y-active.y)<1.5 && Math.abs(indicator.width-active.width)<1.5 && Math.abs(indicator.height-active.height)<1.5;
                    }""",arg=group_name)

                for group_name, labels in (('Activity period',('7 days','30 days')),('Activity metric',('Audit attempts','Discovery'))):
                    group = page.get_by_role('group',name=group_name,exact=True)
                    expect(group.locator('.ov-filter-indicator')).to_have_css('transition-duration','0.24s, 0.24s, 0.24s')
                    for label in labels:
                        group.get_by_role('button',name=label,exact=True).click()
                        expect_glide(group_name,label)
                page.emulate_media(reduced_motion='reduce')
                for group_name, label in (('Activity period','7 days'),('Activity metric','Audit attempts')):
                    group = page.get_by_role('group',name=group_name,exact=True)
                    group.get_by_role('button',name=label,exact=True).click()
                    expect_glide(group_name,label)
                    expect(group.locator('.ov-filter-indicator')).to_have_css('transition-duration','0s')
                page.emulate_media(reduced_motion='no-preference')
                page.get_by_role('button',name='30 days',exact=True).click()
                page.get_by_role('button',name='Discovery',exact=True).click()
                filters = page.get_by_role('group',name='Filter available businesses')
                filters.evaluate("(el) => el.scrollIntoView({block:'center',behavior:'instant'})")
                region = page.get_by_role('region',name='Opportunity intelligence table')
                initial_height = region.evaluate('(el) => el.getBoundingClientRect().height')
                initial_scroll = page.evaluate('window.scrollY')
                for label in ('Pending','Approved','Evidence gaps','Recent','All'):
                    filters.get_by_role('button',name=label,exact=True).click()
                    expect(filters.get_by_role('button',name=label,exact=True)).to_have_attribute('aria-pressed','true')
                    expect_glide('Filter available businesses',label)
                    assert abs(region.evaluate('(el) => el.getBoundingClientRect().height') - initial_height) < 1
                    assert abs(page.evaluate('window.scrollY') - initial_scroll) <= 2
                page.emulate_media(reduced_motion='reduce')
                filters.get_by_role('button',name='Approved',exact=True).click()
                expect(filters.locator('.ov-filter-indicator')).to_have_css('transition-duration','0s')
                filters.get_by_role('button',name='All',exact=True).click()
                page.emulate_media(reduced_motion='no-preference')
                page.set_viewport_size({'width':1440,'height':900})
                page.get_by_role('textbox',name='Search available records').fill('no matching record')
                expect(page.get_by_text('No matching available records.')).to_be_visible()
                page.get_by_role('button',name='Investigate evidence gaps',exact=False).click()
                expect(page.get_by_role('textbox',name='Search available records')).to_have_value('')
                expect(page.get_by_role('button',name='Evidence gaps',exact=True)).to_have_attribute('aria-pressed','true')
                expect(page.get_by_role('button',name='Juniper Wellness Studio',exact=True)).to_be_visible()
                expect(page.get_by_role('button',name='Northstar Fabrication',exact=True)).to_have_count(0)
                page.get_by_role('button',name='Approved',exact=True).click()
                expect(page.get_by_role('button',name='Harborlight Software',exact=True)).to_be_visible()
                expect(page.get_by_role('button',name='Juniper Wellness Studio',exact=True)).to_have_count(0)
                page.get_by_role('button',name='All',exact=True).click()
                page.get_by_role('combobox',name='Sort available records').select_option('name')
                expect(page.locator('.ov-unified tbody tr').first.get_by_role('button',name='Blue Finch Accounting',exact=True)).to_be_visible()
                page.get_by_role('button',name='Inspect failed research',exact=False).click()
                expect(page.get_by_role('heading',name='Recent failed runs')).to_be_visible()
                expect_glide('Research filter','Failed runs')
                page.get_by_role('group',name='Research filter').get_by_role('button',name='All recent runs',exact=True).click()
                expect_glide('Research filter','All recent runs')
                assert not requests
                page.get_by_role('link',name='Exit preview').click()
                expect(page.locator('.overview-business-count')).to_have_text('0')
            finally:
                browser.close()
        assert snapshot(db) == before
    finally:
        server.terminate()
        server.wait(timeout=10)
