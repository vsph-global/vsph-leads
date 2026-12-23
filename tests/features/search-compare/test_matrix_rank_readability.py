"""Exercise the real preview build, using only local files and synthetic records."""
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

DIST = Path(os.getenv('VSPH_TEST_FRONTEND_DIST') or Path(__file__).resolve().parents[3] / 'frontend/dist')
ORIGIN = 'http://zero-network.test'


@pytest.mark.skipif(not (DIST / 'index.html').is_file(), reason='Build frontend first')
def test_attribute_matrix_and_score_meanings():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page = browser.new_page(viewport={'width': 1600, 'height': 1000})
            unexpected = []

            def files_only(route):
                path = urlsplit(route.request.url).path
                file = DIST / ('index.html' if path == '/preview' else path.lstrip('/'))
                if (route.request.url.startswith(ORIGIN + '/') and file.is_relative_to(DIST)
                        and not path.startswith('/api/') and file.is_file()):
                    route.fulfill(path=file, content_type=mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
                else:
                    unexpected.append(route.request.url)
                    route.abort()

            page.route('**/*', files_only)
            page.goto(ORIGIN + '/preview?view=discover&scenario=decision-states&q=')
            for name in ['Cedar & Vale Dental', 'Northstar Fabrication']:
                page.get_by_role('checkbox', name='Select '+name+' for comparison').check()
            page.get_by_role('button', name='Compare selected (2)').click()
            table = page.get_by_role('table', name='Stored business comparison')
            expect(table).to_be_visible()
            dossier=page.locator('.discover-dossier-viewport .discover-detail')
            expect(dossier).to_have_css('transition-duration','0.22s, 0.18s')
            page.emulate_media(reduced_motion='reduce')
            expect(dossier).to_have_css('transition-duration','0s')
            page.emulate_media(reduced_motion='no-preference')
            headers = table.get_by_role('columnheader')
            expect(headers).to_have_text(['Attribute', 'Cedar & Vale Dental', 'Northstar Fabrication'])
            audits = table.get_by_role('row').filter(has=page.get_by_role('rowheader', name='Latest stored audit', exact=True))
            cells = audits.get_by_role('cell')
            expect(cells.nth(0)).to_contain_text('Not audited · unknown, not zero')
            expect(cells.nth(1)).to_contain_text('partial · 2 of 6 checks measured')
            assert cells.nth(1).evaluate("""cell => cell.headers.split(' ').map(id => document.getElementById(id).textContent)""") == ['Latest stored audit', 'Northstar Fabrication']
            # When a reader narrows the whole viewport, comparisons stay by attribute.
            assert cells.nth(0).bounding_box()['y'] == cells.nth(1).bounding_box()['y']
            expect(table.get_by_role('rowheader',name='Audit eligibility',exact=True)).to_have_count(0)
            disclosure=page.get_by_role('button',name='More evidence details',exact=True)
            disclosure.click()
            expect(table.get_by_role('rowheader',name='Audit eligibility',exact=True)).to_be_visible()
            page.get_by_role('button',name='Hide evidence details',exact=True).click()
            expect(table.get_by_role('rowheader',name='Audit eligibility',exact=True)).to_have_count(0)
            page.set_viewport_size({'width': 390, 'height': 844})
            expect(cells.nth(0).locator('.compare-business-key')).to_be_visible()
            assert cells.nth(1).bounding_box()['y'] > cells.nth(0).bounding_box()['y']
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.get_by_role('button', name='Back to results').click()
            page.get_by_role('button', name='Ranked', exact=True).click()
            rank = page.get_by_role('region', name='Ranked opportunities').get_by_role('button').first
            expect(rank).to_contain_text('Score 0–100/100')
            expect(rank).to_contain_text('0% factor coverage')
            assert not unexpected, unexpected
        finally:
            browser.close()
