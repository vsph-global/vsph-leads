"""The populated dossier is a local, immutable presentation fixture."""
import os
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:18779'
pytestmark = pytest.mark.skipif(not (ROOT/'frontend/dist/index.html').exists(), reason='Build frontend first')


def test_populated_preview_company_dossier_never_calls_api(tmp_path):
    db = tmp_path/'dossier.db'
    initialize(db)
    with TestClient(create_app(db, 18779), base_url=BASE, client=('127.0.0.1', 52000)) as api, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        context = browser.new_context(viewport={'width':1440,'height':900}, reduced_motion='reduce')
        requests, errors = [], []

        def dispatch(route):
            request = route.request
            url = urlsplit(request.url)
            if not request.url.startswith(BASE+'/') or url.path.startswith('/api/') or request.method!='GET':
                requests.append((request.method,request.url))
                return route.abort()
            response = api.get(url.path+('?' + url.query if url.query else ''))
            return route.fulfill(status=response.status_code, body=response.content,
                                 content_type=response.headers.get('content-type','application/octet-stream'))

        context.route('**/*', dispatch)
        page = context.new_page()
        page.on('pageerror', lambda error:errors.append(str(error)))
        try:
            page.goto(BASE+'/preview?view=discover&scenario=normal&q=')
            page.get_by_role('button',name='Cedar & Vale Dental',exact=False).click()
            detail=page.get_by_role('region',name='Business detail')
            expect(detail.get_by_role('heading',name='Cedar & Vale Dental')).to_be_visible()
            expect(detail.get_by_text('Fictional preview. Live research, saving and exports are disabled.')).to_be_visible()
            nav=detail.get_by_role('group',name='Dossier section')
            nav.get_by_role('button',name='Research',exact=True).click()
            audit=detail.get_by_role('region',name='Website audit',exact=True)
            expect(audit.get_by_role('list',name='Website checks')).to_be_visible()
            expect(audit.get_by_text('2 / 6',exact=True)).to_be_visible()
            expect(audit.get_by_role('button',name='Run website audit')).to_be_disabled()
            page.screenshot(path=str(tmp_path/'preview-audit-desktop.png'),full_page=True)
            detail.get_by_role('button',name='Contacts',exact=True).click()
            contacts=detail.get_by_role('region',name='Contact research')
            expect(contacts.get_by_text('hello@cedar-vale-dental.example.test')).to_be_visible()
            expect(contacts.get_by_role('button',name='Run contact research')).to_be_disabled()
            expect(contacts.get_by_role('link')).to_have_count(0)
            page.screenshot(path=str(tmp_path/'preview-contacts-desktop.png'),full_page=True)
            detail.get_by_role('button',name='Investigation',exact=True).click()
            investigation=detail.get_by_role('region',name='Adaptive investigation')
            expect(investigation.get_by_text('Business identity',exact=True)).to_be_visible()
            expect(investigation.get_by_role('button',name='Start investigation')).to_be_disabled()
            investigation.get_by_text('Limitations and next evidence',exact=True).click()
            expect(investigation.get_by_text('No model calls or live requests were made in this preview.')).to_be_visible()
            nav.get_by_role('button',name='Opportunity',exact=True).click()
            expect(detail.get_by_role('region',name='Opportunity assessment')).to_be_visible()
            detail.get_by_role('button',name='Review',exact=True).click()
            review=detail.get_by_role('region',name='Review queue')
            expect(review.get_by_role('heading',name='Current review')).to_be_visible()
            expect(review.get_by_role('button',name='Record review')).to_be_disabled()
            expect(review.get_by_role('button',name='Export opportunities')).to_be_disabled()
            page.screenshot(path=str(tmp_path/'preview-review-desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            expect(review).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.screenshot(path=str(tmp_path/'preview-review-mobile.png'),full_page=True)
            nav.get_by_role('button',name='Evidence',exact=True).click()
            expect(detail.get_by_role('heading',name='Source evidence')).to_be_visible()
            evidence=detail.locator('details.profile-source').filter(has=page.locator('.profile-source-provenance')).first
            evidence.locator(':scope > summary').click()
            expect(evidence.get_by_text('Observed business name',exact=True)).to_be_visible()
            technical=evidence.locator('.profile-source-provenance')
            expect(technical).not_to_have_attribute('open','')
            technical.locator(':scope > summary').click()
            expect(technical.get_by_text('Observation ID',exact=True)).to_be_visible()
            expect(technical.get_by_text('Policy version',exact=True)).to_be_visible()
            expect(detail.get_by_role('link')).to_have_count(0)
            detail.get_by_role('button',name='Back to results').click()
            page.get_by_role('button',name='Juniper Wellness Studio',exact=False).click()
            nav.get_by_role('button',name='Research',exact=True).click()
            expect(detail.get_by_role('region',name='Website audit').get_by_text('0 / 6',exact=True)).to_be_visible()
            detail.get_by_role('button',name='Contacts',exact=True).click()
            expect(detail.get_by_role('region',name='Contact research').get_by_text('No supported public channel has been recorded for this example.')).to_be_visible()
            assert not requests,requests
            assert not errors,errors
        finally:
            browser.close()
