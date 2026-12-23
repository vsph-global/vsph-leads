"""Real same-origin UI; only synthetic recordings and a temporary workspace."""
import os
import subprocess
import sys
import time

import httpx
from playwright.sync_api import expect, sync_playwright
import pytest
from vsph_leads.db import ROOT


def assert_unified_search(page, base):
    preview_url = base + '/preview?view=discover&q='
    page.goto(preview_url)
    page.emulate_media(reduced_motion='reduce')
    page.evaluate("""() => {
        sessionStorage.setItem('vsphDiscoverRecentV1', JSON.stringify(['Production only']));
        sessionStorage.setItem('vsphDiscoverPreviewRecentV1', JSON.stringify(['Dental Clinics','Astra Forge']));
    }""")
    page.reload()
    search = page.get_by_label('Search by business, website, industry or location')
    panel = page.get_by_role('dialog', name='Search suggestions')
    search.click()
    expect(search).to_have_attribute('autocomplete', 'off')
    expect(search).to_have_css('outline-style', 'none')
    expect(panel).to_have_count(1)
    expect(panel).to_be_visible()
    expect(panel.get_by_role('button', name='Dental Clinics', exact=True)).to_be_visible()
    expect(panel.get_by_text('Production only', exact=True)).to_have_count(0)
    expect(panel.get_by_role('button', name='Dental clinic', exact=True)).to_be_visible()
    expect(panel.get_by_role('button', name='Browse all stored businesses')).to_be_visible()
    expect(panel.get_by_text('Stored search does not perform live discovery.')).to_be_visible()
    expect(panel).to_have_css('animation-name', 'none')
    page.keyboard.press('ArrowDown')
    expect(panel.get_by_role('button', name='Dental Clinics', exact=True)).to_be_focused()
    page.keyboard.press('Enter')
    expect(search).to_have_value('Dental Clinics')
    expect(panel).to_have_count(0)
    page.reload()
    search.click()
    expect(panel.get_by_role('button', name='Dental Clinics', exact=True)).to_be_visible()
    page.get_by_role('button', name='Clear search input', exact=True).click()
    expect(panel.get_by_role('button', name='Astra Forge', exact=True)).to_be_visible()
    panel.get_by_role('button', name='Remove recent search Astra Forge').click()
    expect(search).to_be_focused()
    expect(panel.get_by_role('button', name='Astra Forge', exact=True)).to_have_count(0)
    search.fill('dental clinics')
    search.press('Enter')
    assert page.evaluate("JSON.parse(sessionStorage.getItem('vsphDiscoverPreviewRecentV1'))") == ['dental clinics']
    page.get_by_role('button', name='Clear search input', exact=True).click()
    panel.get_by_role('button', name='Clear all').click()
    expect(panel.get_by_text('Recent searches', exact=True)).to_have_count(0)
    assert page.evaluate("sessionStorage.getItem('vsphDiscoverPreviewRecentV1')") is None
    assert page.evaluate("JSON.parse(sessionStorage.getItem('vsphDiscoverRecentV1'))") == ['Production only']
    search.fill('Unsubmitted query')
    url = page.url
    search.dispatch_event('compositionstart')
    search.press('Enter')
    assert page.url == url
    search.dispatch_event('compositionend')
    search.press('Escape')
    expect(panel).to_have_count(0)
    expect(search).to_be_focused()
    search.click()
    expect(panel).to_be_visible()
    # The autocomplete intentionally overlays the left rail. Click the exposed canvas,
    # not a covered button; this exercises genuine pointer dismissal.
    canvas = page.locator('.discover-workspace').bounding_box()
    assert canvas is not None
    point = {'x': canvas['x'] + canvas['width'] - 12, 'y': canvas['y'] + 12}
    assert page.evaluate("""p => !document.elementFromPoint(p.x,p.y)?.closest('.discover-suggestions')""", point)
    page.mouse.click(point['x'], point['y'])
    expect(panel).to_have_count(0)
    page.get_by_role('button', name='Businesses', exact=True).click()
    for viewport in [{'width':390,'height':844},{'width':1280,'height':480},{'width':1536,'height':864}]:
        page.set_viewport_size(viewport)
        # Reopen explicitly: filling the identical value need not dispatch an input event.
        search.click()
        search.fill('x' * 200)
        expect(panel).to_be_visible()
        assert panel.evaluate("""el => {
            const r=el.getBoundingClientRect(),v=document.documentElement;
            return r.left>=0&&r.right<=v.clientWidth+1&&r.top>=0&&r.bottom<=v.clientHeight+1;
        }""")
        assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
        search.press('Escape')
    page.evaluate("sessionStorage.setItem('vsphDiscoverPreviewRecentV1','{broken')")
    page.goto(preview_url)
    search.click()
    expect(panel.get_by_role('button',name='Sample City',exact=True)).to_be_visible()
    expect(panel.get_by_role('button',name='Startup',exact=True)).to_have_count(0)
    page.evaluate("""() => {
        for(const method of ['getItem','setItem','removeItem']){
            const original=Storage.prototype[method];
            Storage.prototype[method]=function(key,...args){
                if(key==='vsphDiscoverPreviewRecentV1')throw new Error('blocked history');
                return original.call(this,key,...args);
            };
        }
    }""")
    search.fill('Software')
    search.press('Enter')
    page.get_by_role('button',name='Clear search input',exact=True).click()
    expect(panel.get_by_role('region',name='Recent searches').get_by_role('button',name='Software',exact=True)).to_be_visible()


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_recorded_discovery_browser(tmp_path):
    db = tmp_path / 'recorded-browser.db'
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    subprocess.run([sys.executable, '-m', 'vsph_leads.cli', '--db', str(db), 'init'], env=env, check=True)
    port = 18766
    base = f'http://127.0.0.1:{port}'
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; '
        'import sys; uvicorn.run(create_app(Path(sys.argv[1]), 18766), host="127.0.0.1", port=18766, proxy_headers=False)',
        str(db)], env=env)
    try:
        for _ in range(100):
            assert server.poll() is None, 'Test server exited'
            try:
                if httpx.get(base + '/api/companies', timeout=0.2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        else:
            pytest.fail('Test server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                search_page = browser.new_page(viewport={'width': 1536, 'height': 864})
                try:
                    assert_unified_search(search_page, base)
                finally:
                    search_page.close()
                page = browser.new_page(viewport={'width': 1280, 'height': 900})
                external, errors = [], []
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(base+'/?view=discover')
                expect(page.get_by_role('region',name='Live discovery',exact=True)).to_be_visible()
                rail = page.get_by_role('region', name='Business results')
                expect(rail).not_to_be_visible()
                toolbar = page.locator('.discover-search-area')
                initial_top = toolbar.bounding_box()['y']
                page.get_by_role('button', name='New research', exact=True).click()
                page.get_by_role('button', name='Recorded discovery', exact=True).click()
                assert abs(toolbar.bounding_box()['y'] - initial_top) <= 2
                preview = page.get_by_role('button', name='Preview recording')
                preview.focus(); page.keyboard.press('Enter')
                expect(page.get_by_role('heading', name='Effective recorded plan')).to_be_visible()
                expect(rail).not_to_be_visible()
                run = page.get_by_role('button', name='Replay synthetic source')
                run.click()
                expect(page.get_by_text('Recorded discovery completed', exact=True)).to_be_visible()
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(0)
                run.click()
                expect(page.get_by_text('Recorded discovery completed', exact=True)).to_be_visible()
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(0)
                # Before refresh, the recorded alias group is source-linked but unverified.
                # Inspect it in a separate read-only page without interrupting the research form.
                linked_page = browser.new_page(viewport={'width': 1280, 'height': 900})
                try:
                    linked_page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                    linked_page.on('pageerror', lambda e: errors.append(str(e)))
                    linked_page.goto(base + '/?view=discover&q=forge')
                    linked_rows = linked_page.locator('.discover-results .discover-rail .result-row')
                    expect(linked_rows).to_have_count(2)
                    expect(linked_rows.locator('.discover-identity-note').get_by_text(
                        'Source-linked aliases · identity unverified', exact=True)).to_be_visible()
                finally:
                    linked_page.close()
                query = page.get_by_label('Recorded query', exact=True)
                for value, outcome in [('blocked', 'Source access blocked'), ('quota', 'Source quota exhausted'),
                                       ('empty', 'No candidates in this recording'), ('error', 'Recorded source error'),
                                       ('unknown', 'Source coverage unknown'), ('partial', 'Partial recorded results')]:
                    query.select_option(value); preview.click(); run.click()
                    expect(page.get_by_text(outcome, exact=True)).to_be_visible()
                query.select_option('forge refresh'); preview.click(); run.click()
                expect(rail).not_to_be_visible()
                page.get_by_role('button', name='Close research', exact=True).click()
                expect(page.get_by_role('region',name='Live discovery',exact=True)).to_be_visible()
                page.get_by_role('button',name='Saved businesses',exact=True).click()
                page.get_by_label('Search by business, website, industry or location').fill('forge')
                page.get_by_role('button', name='Search', exact=True).click()
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(2)
                conflict_row = rail.locator('.result-row').filter(has_text='Conflicting website hints · ambiguous')
                expect(conflict_row).to_have_count(1)
                expect(conflict_row.get_by_text('Conflicting website hints · ambiguous', exact=True)).to_be_visible()
                expect(conflict_row.locator('.discover-identity-note')).to_have_text('Identity ambiguous')
                expect(conflict_row.get_by_text('Source-linked aliases · identity unverified', exact=True)).to_have_count(0)
                page.set_viewport_size({'width': 390, 'height': 844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.reload()
                # TCT-006 preserves the active stored-search query across reload.
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(2)
                expect(page.get_by_label('Search by business, website, industry or location')).to_have_value('forge')
                # The preview uses actual Discover, profile and comparison components without API traffic.
                requests = []
                page.on('request', lambda req: requests.append(req.url) if '/api/' in req.url else None)
                page.goto(base+'/preview?view=discover&scenario=long-names&q=')
                expect(page.get_by_text('Fictional data · read-only · not your workspace',exact=True)).to_be_visible()
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(6)
                header = page.locator('.discover-results-head')
                expect(header.get_by_role('button', name='Businesses', exact=True)).to_be_visible()
                expect(header.get_by_role('button', name='Ranked', exact=True)).to_be_visible()
                expect(header.get_by_role('button', name='Refresh', exact=True)).to_have_count(0)
                expect(header.get_by_role('button', name='Last updated', exact=True)).to_have_count(0)
                expect(header.get_by_text('6 stored businesses', exact=True)).to_have_count(0)
                expect(page.get_by_role('region', name='Business detail')).not_to_be_visible()
                assert rail.evaluate("""el => {
                    const r=el.getBoundingClientRect(), pane=el.closest('.discover-workspace').getBoundingClientRect();
                    return Math.abs(r.width-pane.width)<3;
                }""")
                expect(rail).to_have_css('border-radius', '16px')
                # Industry avatars use local SVGs, not remote or invented logos.
                for label, icon in [('Blue Finch Accounting','accounting'),('Cedar & Vale Dental','health'),('Harborlight Software','software'),('Juniper Wellness Studio','wellness'),('Meridian Cycle Works','retail'),('Northstar Fabrication','manufacturing')]:
                    avatar = page.get_by_role('button', name=label, exact=False).locator('.business-avatar')
                    expect(avatar.locator(f'svg[data-icon="{icon}"]')).to_be_visible()
                # Long labels must not vertically shift the selection and identity columns.
                rows = page.locator('.discover-results .discover-rail .result-row')
                expect(rows).to_have_count(6)
                for metadata in rows.locator('.discover-row-meta').all():
                    expect(metadata.locator('svg')).to_have_count(0)
                    assert '·' not in metadata.inner_text()
                for row in rows.all():
                    assert row.evaluate("""el => {
                        const check = el.querySelector('.compare-select').getBoundingClientRect();
                        const avatar = el.querySelector('.business-avatar').getBoundingClientRect();
                        const name = el.querySelector('.discover-row-content strong').getBoundingClientRect();
                        return Math.abs(check.top + check.height/2 - avatar.top - avatar.height/2) < 1.5
                            && Math.abs(name.top - avatar.top) < 1.5;
                    }""")
                assert rows.evaluate_all("""els => {
                    const xs = els.map(el => el.querySelector('.discover-row-content').getBoundingClientRect().left);
                    return Math.max(...xs) - Math.min(...xs) < 1.5;
                }""")
                page.set_viewport_size({'width': 1536, 'height': 864})
                assert rail.evaluate("""el => {
                    const workspace=el.closest('.discover-workspace');
                    const r=el.getBoundingClientRect(), pane=workspace.getBoundingClientRect();
                    return r.width>=340 && r.width<=441 && r.width<pane.width*.5
                        && getComputedStyle(workspace).backgroundColor==='rgba(0, 0, 0, 0)';
                }""")
                # The empty detail must share the result rail's grid row, never create a second implicit row.
                assert page.locator('.discover-standby').evaluate("el=>getComputedStyle(el).gridRowStart")=='1'
                # Fixed column axes are independent of the lengths of the industry and status labels.
                assert rows.evaluate_all("""els => {
                    const loc = els.map(el => el.querySelector('.discover-location').getBoundingClientRect().left);
                    const obs = els.map(el => el.querySelector('.discover-observation-count').getBoundingClientRect().left);
                    const industry = els.map(el => el.querySelector('.discover-industry').getBoundingClientRect().left);
                    return Math.max(...loc)-Math.min(...loc)<1.5
                      && loc.every((x,i)=>Math.abs(x-obs[i])<1.5 && x>industry[i]+1);
                }""")
                check = rows.first.get_by_role('checkbox')
                shape = rows.first.locator('.discover-check-shape')
                card = rows.first.locator('.company-card')
                # Pointer press belongs to the row, not an inset rectangle on its button.
                page.emulate_media(reduced_motion='reduce')
                card.hover()
                idle = rows.first.evaluate("el => getComputedStyle(el).backgroundColor")
                page.mouse.down()
                try:
                    expect(card).to_have_css('box-shadow', 'none')
                    expect(rows.first).not_to_have_css('background-color', idle)
                    expect(card).to_have_attribute('aria-pressed', 'false')
                finally:
                    page.get_by_role('button', name='Businesses', exact=True).hover()
                    page.mouse.up()
                check.focus()
                page.keyboard.press('Tab')
                expect(card).to_be_focused()
                expect(card).to_have_css('outline-style', 'solid')
                page.emulate_media(reduced_motion='no-preference')
                expect(shape).to_have_css('border-radius', '4px')
                expect(shape.locator('path')).to_have_css('stroke-dashoffset', '1px')
                check.focus()
                page.keyboard.press('Space')
                expect(check).to_be_checked()
                expect(shape).to_have_css('border-radius', '50%')
                expect(shape.locator('path')).to_have_css('stroke-dashoffset', '0px')
                expect(card).to_have_attribute('aria-pressed', 'false')
                page.keyboard.press('Space')
                expect(check).not_to_be_checked()
                expect(shape).to_have_css('border-radius', '4px')
                page.emulate_media(reduced_motion='reduce')
                expect(shape).to_have_css('transition-duration', '0s')
                check.check()
                expect(shape).to_have_css('border-radius', '50%')
                check.uncheck()
                page.emulate_media(reduced_motion='no-preference')
                # The side-by-side selected-row hover assertion requires desktop.
                page.get_by_role('button', name='Cedar & Vale Dental and Community', exact=False).click()
                expect(page.get_by_role('region', name='Intelligence snapshot')).to_be_visible()
                dossier = page.get_by_role('region', name='Business detail')
                sections = dossier.get_by_role('group', name='Dossier section')
                expect(sections.get_by_role('button', name='Operations', exact=True)).to_have_count(0)
                expect(dossier.get_by_role('heading', name='Local operations')).to_have_count(0)
                expect(page.locator('.profile-identity .business-avatar svg[data-icon="health"]')).to_be_visible()
                selected_card = rows.locator('.company-card[aria-pressed=true]')
                selected_card.hover()
                page.mouse.down()
                try:
                    expect(selected_card).to_have_css('box-shadow', 'none')
                    expect(selected_card).to_have_attribute('aria-pressed', 'true')
                finally:
                    page.mouse.up()
                expect(page.get_by_role('heading', name='Resolve website identity')).to_be_visible()
                page.get_by_role('region', name='Recommended next action').get_by_role('button', name='Inspect evidence').click()
                expect(page.get_by_text('Directory record', exact=True).first).to_be_visible()
                source = page.locator('.profile-source').first
                source.locator(':scope > summary').click()
                expect(source).to_have_attribute('open', '')
                provenance = source.locator('.profile-source-provenance')
                expect(provenance.get_by_text('Source ID', exact=True)).not_to_be_visible()
                provenance.locator(':scope > summary').click()
                expect(provenance.get_by_text('Source ID', exact=True)).to_be_visible()
                page.get_by_role('button', name='Research', exact=True).click()
                page.locator('.profile-research-plans summary').click()
                page.get_by_role('button', name='Configure website audit', exact=True).click()
                expect(page.get_by_role('heading', name='Website audit', exact=True)).to_be_visible()
                expect(page.locator('.discover-research').get_by_text('Cedar & Vale Dental and Community', exact=False).first).to_be_visible()
                page.get_by_role('button', name='Preview effective plan').click()
                expect(page.get_by_role('heading', name='Effective plan')).to_be_visible()
                page.get_by_role('button', name='Close research', exact=True).click()
                page.get_by_role('button', name='Back to results', exact=True).click()
                page.get_by_role('button', name='New research', exact=True).click()
                page.get_by_role('button', name='Business discovery', exact=True).click()
                page.get_by_label('Research query (required)').fill('Dental')
                page.get_by_role('button', name='Preview effective plan').click()
                expect(page.get_by_role('heading', name='Effective plan')).to_be_visible()
                page.get_by_role('button', name='Close research', exact=True).click()
                # The example model control belongs to Web search, not saved records.
                page.get_by_role('button',name='Web search',exact=True).click()
                selector = page.get_by_title('Choose model', exact=True)
                expect(selector).to_have_accessible_name('GPT-OSS 20B')
                expect(selector.locator('img')).to_have_attribute('src', '/branding/models/openai.svg')
                # Opening and resizing an anchored menu must not add horizontal document overflow.
                expect(selector.locator('svg[data-icon="chevron-down"]')).to_be_visible()
                for viewport in [{'width': 390, 'height': 844}, {'width': 1536, 'height': 864}, {'width': 1280, 'height': 720}]:
                    page.set_viewport_size(viewport)
                    before = page.evaluate('document.documentElement.scrollWidth')
                    selector.click()
                    expect(selector).to_have_attribute('aria-expanded', 'true')
                    panel = page.locator('.discover-model-control .toolbar-popover-panel')
                    expect(panel).to_be_visible()
                    assert panel.evaluate('(el) => {const r=el.getBoundingClientRect(), v=document.documentElement; return r.left >= 11 && r.right <= v.clientWidth-11 && r.top >= 0 && r.bottom <= v.clientHeight+1}')
                    assert page.evaluate('document.documentElement.scrollWidth') <= before
                    page.keyboard.press('Escape')
                    expect(selector).to_have_attribute('aria-expanded', 'false')
                    expect(selector).to_be_focused()
                selector.click()
                choices = page.get_by_label('Available model choices', exact=True)
                expect(choices.get_by_role('button', name='GPT-OSS 20B', exact=True)).to_have_attribute('aria-pressed', 'true')
                expect(choices.get_by_role('button', name='Llama 3.3 70B', exact=True).locator('img')).to_have_attribute('src', '/branding/models/meta.svg')
                choices.get_by_role('button', name='Gemini Flash', exact=True).click()
                expect(selector).to_have_accessible_name('Gemini Flash')
                expect(selector.locator('img')).to_have_attribute('src', '/branding/models/gemini.svg')
                expect(selector).to_be_visible()
                expect(selector).to_have_attribute('aria-expanded', 'false')
                expect(choices).to_have_count(0)
                page.set_viewport_size({'width': 1280, 'height': 900})
                page.get_by_role('button',name='Saved businesses',exact=True).click()
                search = page.get_by_label('Search by business, website, industry or location')
                before = search.bounding_box()
                page.get_by_role('button', name='Ranked', exact=True).click()
                expect(search).to_be_visible()
                expect(search).to_have_attribute('placeholder','Search assessments')
                assert abs(search.bounding_box()['x'] - before['x']) <= 1
                assert abs(search.bounding_box()['y'] - before['y']) <= 1
                expect(page.get_by_role('button', name='Ranking method', exact=True)).to_be_visible()
                ranked = page.get_by_role('region', name='Ranked opportunities')
                expect(ranked.locator('.ranked-row')).to_have_count(3)
                expect(ranked.locator('details')).to_have_count(0)
                expect(ranked.locator('.rank-coverage')).to_have_count(3)
                expect(page.get_by_role('region', name='Business detail')).not_to_be_visible()
                first_ranked=ranked.locator('.ranked-row').first.get_by_role('button')
                first_ranked.click()
                expect(first_ranked).to_have_attribute('aria-pressed','true')
                expect(page.get_by_role('region',name='Opportunity assessment')).to_be_visible()
                expect(page.get_by_text('Qualification rationale',exact=True)).to_be_visible()
                page.get_by_role('button',name='Back to results',exact=True).click()
                expect(first_ranked).to_be_focused()
                page.get_by_role('button',name='Filters',exact=True).click()
                page.get_by_label('Qualification outcome').select_option('qualified')
                page.get_by_role('button',name='Apply filters').click()
                expect(ranked.get_by_role('heading',name='No matching assessments')).to_be_visible()
                page.get_by_role('button',name='Remove outcome filter').click()
                expect(ranked.locator('.ranked-row')).to_have_count(3)
                search.fill('Northstar')
                search.press('Enter')
                expect(ranked.locator('.ranked-row')).to_have_count(1)
                expect(ranked.locator('.ranked-row').first).to_contain_text('Northstar')
                page.get_by_role('button',name='Businesses',exact=True).click()
                expect(search).to_have_value('Northstar')
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(1)
                page.goto(base+'/preview?view=discover&scenario=large&q=')
                page.get_by_role('button',name='Ranked',exact=True).click()
                expect(ranked.locator('.ranked-row')).to_have_count(10)
                search.fill('Harborlight Software 58')
                search.press('Enter')
                expect(ranked.locator('.ranked-row')).to_have_count(1)
                expect(ranked.locator('.ranked-row').first).to_contain_text('Harborlight Software 58')
                assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
                page.goto(base+'/preview?view=discover&scenario=decision-states&q=&company=preview-discover-1')
                expect(page.get_by_role('region', name='Business detail')).not_to_be_visible()
                assert 'company=' not in page.url
                first = page.get_by_role('button', name='Cedar & Vale Dental', exact=False)
                first.focus()
                page.keyboard.press('Enter')
                heading = page.get_by_role('heading', name='Cedar & Vale Dental', exact=True)
                expect(heading).to_be_focused()
                expect(heading).to_have_css('outline-style', 'none')
                expect(page.get_by_role('heading', name='Resolve conflicting evidence')).to_be_visible()
                page.reload()
                expect(page.get_by_role('region', name='Business detail')).not_to_be_visible()
                assert 'company=' not in page.url
                page.get_by_role('button', name='Northstar Fabrication', exact=False).click()
                expect(page.get_by_role('heading', name='Review measured findings')).to_be_visible()
                page.get_by_role('button', name='Harborlight Software', exact=False).click()
                expect(page.get_by_role('heading', name='Inspect available audit options')).to_be_visible()
                page.get_by_role('button', name='Juniper Wellness Studio', exact=False).click()
                expect(page.get_by_role('heading', name='Discover website identity')).to_be_visible()
                page.get_by_role('region',name='Recommended next action').get_by_role('button', name='Configure discovery').click()
                expect(page.get_by_label('Research query (required)')).to_have_value('Juniper Wellness Studio')
                page.goto(base+'/preview')
                page.get_by_role('button', name='Workspace Discover').click()
                expect(page.locator('.discover-results .discover-rail .result-row')).to_have_count(6)
                expect(page.get_by_role('region', name='Business detail')).to_be_visible()
                assert 'company=preview-discover-1' in page.url
                assert not requests, requests
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not external, external
                assert not errors, errors
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
