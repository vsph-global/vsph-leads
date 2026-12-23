"""TCT-012 real loopback UI: stored facets, honest comparison, retained context."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:18770'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'
SEEDS = [ASTER, {'business_name': 'Bracket Manufacturing (fictional)',
                 'website_url': 'https://bracket.example.test/', 'industry': 'Manufacturing',
                 'city': 'Sample City', 'region': 'North', 'country': 'Fictionland'},
         {'business_name': 'Crate Logistics (fictional)', 'industry': 'Logistics',
          'city': 'Other City', 'region': 'South', 'country': 'Elsewhere'}]


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_facet_compare_and_context(tmp_path):
    db = tmp_path / 'search-compare-browser.db'
    initialize(db)
    with TestClient(create_app(db, 18770), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        for seed in SEEDS:
            assert client.post('/api/companies/import', json=seed, headers=headers).status_code == 200
        assert client.post(f'/api/companies/{ASTER_ID}/audits',
                           json={'request_id': 'browser-compare', 'confirmed': True},
                           headers=headers).status_code == 200
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; import sys; '
        'uvicorn.run(create_app(Path(sys.argv[1]),18770),host="127.0.0.1",port=18770,proxy_headers=False)',
        str(db)], env=dict(os.environ, PYTHONPATH=str(ROOT / 'src')))
    try:
        for _ in range(100):
            assert server.poll() is None
            try:
                if httpx.get(BASE + '/api/search', timeout=.2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        else:
            pytest.fail('Server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                external, writes, errors = [], [], []
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(BASE + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method == 'POST' else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(BASE+'/?view=discover')
                expect(page.get_by_role('button', name='Web search', exact=True)).to_have_attribute('aria-pressed','true')
                page.get_by_role('button', name='Saved businesses', exact=True).click()
                expect(page.get_by_role('button', name='Saved businesses', exact=True)).to_have_attribute('aria-pressed','true')
                expect(page.locator('.discover-rail .result-row')).to_have_count(3)
                expect(page.get_by_role('button', name='Compare selected (0)', exact=True)).to_have_count(0)

                rail = page.get_by_role('region', name='Business results')
                initial_top = rail.bounding_box()['y']
                trigger = page.get_by_role('button', name='Filters', exact=True)
                trigger.click()
                panel = page.locator('.discover-filter-popover .toolbar-popover-panel')
                apply = panel.get_by_role('button', name='Apply filters')
                reset = panel.get_by_role('button', name='Reset all')
                expect(apply).to_be_disabled()
                expect(reset).to_be_disabled()
                expect(panel.locator('select')).to_have_count(5)
                expect(panel.get_by_role('group', name='Location')).to_be_visible()
                assert abs(rail.bounding_box()['y'] - initial_top) <= 2
                assert panel.evaluate("""el => {
                    const r=el.getBoundingClientRect(),v=document.documentElement;
                    return r.left>=0 && r.right<=v.clientWidth+1 && r.top>=0 && r.bottom<=v.clientHeight+1;
                }""")
                panel.get_by_label('City', exact=True).select_option('Sample City')
                expect(apply).to_be_enabled()
                expect(page.locator('.discover-rail .result-row')).to_have_count(3)
                reset.click()
                expect(apply).to_be_disabled()
                expect(panel.get_by_label('City', exact=True)).to_have_value('')
                panel.get_by_label('City', exact=True).select_option('Sample City')
                # Exercise Escape even when a previously focused control became disabled.
                page.keyboard.press('Escape')
                expect(panel).to_have_count(0)
                expect(trigger).to_be_focused()
                trigger.click()
                expect(panel.get_by_label('City', exact=True)).to_have_value('')
                panel.get_by_label('City', exact=True).select_option('Sample City')
                panel.get_by_label('Industry', exact=True).select_option('Manufacturing')
                apply.click()
                expect(page.locator('.discover-rail .result-row')).to_have_count(1)
                page.get_by_role('button', name='Remove industry filter').click()
                expect(page.locator('.discover-rail .result-row')).to_have_count(2)
                page.go_back()
                expect(page.locator('.discover-rail .result-row')).to_have_count(1)
                page.go_back()
                expect(page.get_by_role('button', name='Filters', exact=True)).to_be_visible()
                expect(page.locator('.discover-rail .result-row')).to_have_count(3)
                page.go_forward()
                expect(page.locator('.discover-rail .result-row')).to_have_count(1)
                page.go_forward()
                expect(page.get_by_role('button', name='Remove city filter')).to_contain_text('Sample City')
                expect(page.locator('.discover-rail .result-row')).to_have_count(2)
                # The sort menu preserves applied filters and uses native keyboard-operable buttons.
                sort_trigger = page.get_by_role('button', name='Sort', exact=True)
                sort_trigger.click()
                menu = page.get_by_role('group', name='Sort by', exact=True)
                expect(menu.get_by_role('button')).to_have_count(4)
                expect(menu.get_by_role('button', pressed=True)).to_have_count(1)
                expect(menu.locator('svg[data-icon="check"]')).to_have_count(1)
                name_sort = menu.get_by_role('button', name='Business name', exact=True)
                expect(name_sort).to_be_focused()
                assert menu.evaluate("""el => {
                    const r=el.closest('.toolbar-popover-panel').getBoundingClientRect();
                    return r.width<=228 && r.left>=0 && r.right<=document.documentElement.clientWidth+1;
                }""")
                for label, icon in [('Business name','building'),('City','map-pin'),('Industry','layers'),('Country','globe')]:
                    expect(menu.get_by_role('button', name=label, exact=True).locator(f'svg[data-icon="{icon}"]')).to_be_visible()
                page.keyboard.press('End')
                expect(menu.get_by_role('button', name='Country', exact=True)).to_be_focused()
                page.keyboard.press('ArrowUp')
                expect(menu.get_by_role('button', name='Industry', exact=True)).to_be_focused()
                page.keyboard.press('Enter')
                expect(menu).to_have_count(0)
                expect(sort_trigger).to_be_focused()
                expect(sort_trigger).to_have_attribute('title','Sort by Industry')
                expect(page.get_by_role('button', name='Remove city filter')).to_contain_text('Sample City')
                expect(page.locator('.discover-rail .company-card').first).to_contain_text('Bracket Manufacturing')
                sort_trigger.click()
                expect(menu.get_by_role('button', name='Industry', exact=True)).to_have_attribute('aria-pressed','true')
                page.keyboard.press('Escape')
                expect(menu).to_have_count(0)
                expect(sort_trigger).to_be_focused()
                sort_trigger.click()
                page.keyboard.press('Home')
                expect(name_sort).to_be_focused()
                page.keyboard.press('Enter')
                expect(sort_trigger).to_have_attribute('title','Sort by Business name')
                expect(page.locator('.discover-rail .company-card').first).to_contain_text('Aster Forge')
                sort_trigger.click()
                prior_url = page.url
                name_sort.click()
                expect(menu).to_have_count(0)
                assert page.url == prior_url
                expect(page.get_by_role('button', name='Remove city filter')).to_be_visible()
                page.get_by_role('button', name='Ranked', exact=True).click()
                expect(page.get_by_label('Search by business, website, industry or location')).to_be_visible()
                expect(page.get_by_role('button', name='Ranking method', exact=True)).to_be_visible()
                page.get_by_role('button', name='Filters (1)', exact=True).click()
                expect(page.get_by_label('Qualification outcome')).to_be_visible()
                expect(panel.get_by_label('City', exact=True)).to_have_value('Sample City')
                page.keyboard.press('Escape')
                page.get_by_role('button', name='Businesses', exact=True).click()
                expect(page.get_by_role('button', name='Remove city filter')).to_contain_text('Sample City')
                aster = page.get_by_role('checkbox', name='Select Aster Forge (fictional) for comparison')
                bracket = page.get_by_role('checkbox', name='Select Bracket Manufacturing (fictional) for comparison')
                aster.click()
                bracket.click()
                compare = page.get_by_role('button', name='Compare selected (2)', exact=True)
                compare.click()
                detail = page.get_by_role('region', name='Business detail')
                expect(detail.get_by_role('heading', name='Compare 2 stored businesses')).to_be_focused()
                expect(detail.get_by_text('2 of 2 stored records', exact=False)).to_be_visible()
                expect(detail.get_by_text('completed ·', exact=False)).to_be_visible()
                expect(detail.get_by_text('Not audited · unknown, not zero', exact=True)).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

                detail.get_by_role('button', name='Back to results').click()
                aster.focus()
                page.keyboard.press('Space')
                expect(page.get_by_role('button', name='Compare selected (1)', exact=True)).to_be_visible()
                page.keyboard.press('Space')
                expect(page.get_by_role('button', name='Compare selected (2)', exact=True)).to_be_visible()

                page.get_by_role('button', name='Aster Forge (fictional)', exact=False).click()
                expect(detail.get_by_role('heading', name='Aster Forge (fictional)')).to_be_focused()
                detail.get_by_role('button', name='Back to results').click()
                expect(page.get_by_role('button', name='Compare selected (2)', exact=True)).to_be_visible()
                expect(page.get_by_role('button', name='Remove city filter')).to_contain_text('Sample City')

                page.reload()
                expect(page.get_by_role('button', name='Compare selected (2)', exact=True)).to_be_visible()
                expect(page.get_by_role('button', name='Remove city filter')).to_contain_text('Sample City')

                assert not writes and not external and not errors, (writes, external, errors)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.get_by_role('button', name='Compare selected (2)', exact=True).click()
                expect(detail.get_by_text('Not audited · unknown, not zero', exact=True)).to_be_visible()
                page.screenshot(path=str(tmp_path / 'stored-compare.png'))
                detail.get_by_role('button',
                    name='Remove Bracket Manufacturing (fictional) from comparison').click()
                expect(detail.get_by_text('Select at least two stored records to compare side by side.',
                                          exact=True)).to_be_visible()
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
