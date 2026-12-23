"""Local lead-generation release acceptance through compiled UI and real API.

Every external provider and public search response is synthetic, including the
business itself. Browser traffic is routed only to the local ASGI application.
"""
import csv
import os
import re
import zipfile
from urllib.parse import urlsplit
from uuid import UUID
from xml.etree import ElementTree

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
import pytest

from vsph_leads import app as application
from vsph_leads.agent_runtime.contracts import ActionProposal, ModelResponse, ProviderError, SearchBackendUnavailable
from vsph_leads.agent_runtime.net import PublicResponse
from vsph_leads.db import ROOT, initialize


BASE = 'http://127.0.0.1:8765'
QUERY = 'Dental clinics in Sampleville'
NAME = 'Westhill Sample Dental'
URL = 'https://westhill.example.test/about'
EMAIL = 'office@westhill.example.test'
KEY = 'synthetic-test-key-not-an-api-credential'
MODEL = 'fixture-model'
NS = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}

pytestmark = pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(),
                                reason='Build frontend first with npm run build')


def _workbook_rows(path):
    """Read actual OOXML workbook content (inline text or shared strings)."""
    with zipfile.ZipFile(path) as document:
        assert document.testzip() is None
        names = document.namelist()
        assert '[Content_Types].xml' in names
        assert 'xl/workbook.xml' in names
        book = ElementTree.fromstring(document.read('xl/workbook.xml'))
        assert book.find('x:sheets/x:sheet', NS) is not None
        sheet = ElementTree.fromstring(document.read('xl/worksheets/sheet1.xml'))
        assert sheet.findall('.//x:f', NS) == []  # no executable formulas
        shared = []
        if 'xl/sharedStrings.xml' in names:
            strings = ElementTree.fromstring(document.read('xl/sharedStrings.xml'))
            shared = [''.join(s.itertext()) for s in strings.findall('x:si', NS)]
        result = []
        for row in sheet.findall('x:sheetData/x:row', NS):
            cells = []
            for cell in row.findall('x:c', NS):
                node = cell.find('x:v', NS)
                if cell.get('t') == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.findall('.//x:t', NS))
                elif cell.get('t') == 's':
                    value = shared[int(node.text)]
                else:
                    value = node.text if node is not None else ''
                cells.append(value)
            result.append(cells)
        return result


def _download(page, scope, button, suffix):
    with page.expect_download() as info:
        scope.get_by_role('button', name=button, exact=True).click()
    download = info.value
    assert download.failure() is None
    assert download.suggested_filename.endswith(suffix)
    return download.path()


def test_local_byok_discovery_save_and_spreadsheet_exports(tmp_path, monkeypatch):
    # No ambient provider configuration or real credentials may affect the test.
    monkeypatch.setattr('vsph_leads.agent_runtime.router._env', lambda: {})
    monkeypatch.setattr('vsph_leads.agent_runtime.live._env', lambda: {})
    searches, providers, homepage_requests = [], [], []

    class OfflineProvider:
        model = MODEL
        searched = False

        def complete(self, request):
            if len(providers) == 2:
                raise ProviderError('HTTP 429: private fixture diagnostic')
            if not self.searched:
                self.searched = True
                return ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': QUERY})])
            return ModelResponse(final={'leads': [
                {'name': NAME, 'source_url': URL, 'location': 'Sampleville',
                 'website': 'https://westhill.example.test/', 'email': EMAIL,
                 'phone': '1234567890'},  # intentionally unsupported
                {'name': 'Unsupported fabricated clinic', 'source_url': 'https://missing.example.test/'},
            ]})

    def fixture_provider(provider, env, *, model=None, mode):
        assert provider == 'groq' and model == MODEL and mode == 'native'
        assert env['GROQ_API_KEY'] == KEY
        providers.append(provider)
        return OfflineProvider()

    def offline_search(self, query, limit=15):
        searches.append(query)
        if len(providers) == 3:
            raise SearchBackendUnavailable('fixture local search service unavailable')
        return [{'rank': 1, 'title': NAME, 'url': URL,
                 'snippet': NAME + ', Sampleville. Business email: ' + EMAIL}]

    def offline_homepage(url, **kwargs):
        homepage_requests.append(url)
        return PublicResponse(200, url, {'content-type': 'text/html'},
            b'<html><head><title>Sample Dental</title><meta name="viewport" content="width=device-width"></head><body>Clinic</body></html>',
            False)

    monkeypatch.setattr('vsph_leads.agent_runtime.site_review.get_public', offline_homepage)
    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider', fixture_provider)
    monkeypatch.setattr('vsph_leads.agent_runtime.search.SearxngSearch.search', offline_search)
    db = tmp_path / 'release.sqlite3'
    initialize(db)
    with TestClient(application.create_app(db, 8765), base_url=BASE,
                    client=('127.0.0.1', 50000)) as api, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            context = browser.new_context(viewport={'width': 1440, 'height': 900},
                                          accept_downloads=True)
            blocked, posts, errors, live_bodies = [], [], [], []

            def dispatch(route):
                request = route.request
                if not request.url.startswith(BASE + '/'):
                    blocked.append(request.url)
                    return route.abort()
                url = urlsplit(request.url)
                path = url.path + ('?' + url.query if url.query else '')
                headers = {k: v for k, v in request.all_headers().items()
                           if k in ('content-type', 'origin', 'sec-fetch-site', 'x-csrf-token')}
                if request.method not in ('GET', 'HEAD'):
                    posts.append(path)
                if request.method == 'POST' and path == '/api/discovery/live':
                    live_bodies.append(request.post_data_json)
                response = api.request(request.method, path, headers=headers,
                                       content=request.post_data_buffer)
                return route.fulfill(status=response.status_code, body=response.content,
                                     content_type=response.headers.get('content-type', 'application/octet-stream'))

            context.route('**/*', dispatch)
            page = context.new_page()
            page.on('pageerror', lambda exc: errors.append(str(exc)))

            # Opening real and synthetic preview pages must not spend credits.
            page.goto(BASE + '/preview')
            expect(page.get_by_text('Fictional data · read-only · not your workspace', exact=True)).to_be_visible()
            page.goto(BASE + '/preview?view=discover')
            expect(page.get_by_role('heading', name='Discover', exact=True)).to_be_visible()
            expect(page.get_by_role('navigation', name='Workspace navigation')).not_to_contain_text('Campaign')
            assert not posts and not providers
            assert api.get('/api/companies').json()['total'] == 0

            # Fresh Discover is already the live workspace. No extra page, pane
            # or second search field, and no provider action on navigation alone.
            page.goto(BASE + '/?view=discover')
            live = page.get_by_role('region', name='Live discovery', exact=True)
            expect(live).to_be_visible()
            expect(page.get_by_role('button', name='Web search', exact=True)).to_have_attribute('aria-pressed','true')
            expect(page.get_by_role('button', name='Close research', exact=True)).to_have_count(0)
            expect(page.get_by_role('textbox')).to_have_count(1)
            expect(live.get_by_text('Configure a provider and model to start live discovery.', exact=True)).to_be_visible()
            prompt = live.get_by_label('Research query', exact=True)
            prompt.fill(QUERY)
            live.get_by_role('button', name='Find leads', exact=True).click()
            expect(live.get_by_role('alert')).to_have_text('Configure a provider and model to start live discovery.')
            assert '/api/discovery/live' not in posts and not providers and not searches
            live.get_by_role('button', name='Open provider settings', exact=True).click()

            # Actual settings form, no provider metadata discovery or preflight.
            panel = page.get_by_role('region', name='AI connection')
            expect(panel).to_be_visible()
            panel.get_by_label('Provider', exact=True).select_option('groq')
            expect(panel.get_by_label('Credential source')).to_have_count(0)
            remember = panel.get_by_role('checkbox', name='Remember key on this device')
            if remember.count():
                remember.uncheck()
            panel.get_by_label('API key', exact=True).fill(KEY)
            panel.get_by_role('button', name='Save API key', exact=True).click()
            expect(panel.get_by_text('API key saved.', exact=True)).to_be_visible()
            expect(panel.get_by_label('API key', exact=True)).not_to_be_visible()
            panel.get_by_label('Model ID', exact=True).fill(MODEL)
            panel.get_by_role('button', name='Save model', exact=True).click()
            expect(panel.get_by_text('Connection not tested.', exact=True)).to_be_visible()
            expect(panel.get_by_role('button',name='Edit connection',exact=True)).to_be_focused()
            expect(panel.get_by_role('button',name='Test connection',exact=True)).to_be_enabled()
            expect(panel.get_by_label('Model ID',exact=True)).to_be_hidden()
            settings = api.get('/api/provider-settings')
            assert settings.is_success and KEY not in settings.text
            assert not providers and not searches

            page.get_by_role('button', name='Workspace Discover', exact=True).click()
            expect(live).to_be_visible()
            expect(prompt).to_have_value(QUERY)
            expect(live.get_by_role('button', name='Find leads', exact=True)).to_be_enabled()
            expect(live.get_by_role('button', name=re.compile(r'^(Open )?[Pp]rovider settings$'))).to_have_count(0)
            expect(live.get_by_text('Provider ready · Groq', exact=True)).to_have_count(0)
            target = live.get_by_label('Target number of leads', exact=True)
            expect(target).to_have_value('25')
            target.select_option('50')
            live.get_by_role('button', name='Find leads', exact=True).click()
            expect(live.get_by_role('heading', name=NAME, exact=True)).to_be_visible(timeout=20_000)
            source=live.get_by_role('link', name='Source: westhill.example.test for '+NAME+' (opens in new tab)')
            expect(source).to_have_attribute('href', URL)
            source.focus();page.keyboard.press('Tab');page.keyboard.press('Shift+Tab')
            expect(source).to_be_focused()
            expect(source).to_have_css('outline-style','solid')
            expect(source).to_have_css('outline-width','2px')
            expect(live.get_by_text('Unsupported fabricated clinic', exact=True)).to_have_count(0)
            evidence=live.locator('details.live-evidence')
            expect(evidence.locator('summary')).to_have_text('Source evidence · 1 excerpt')
            expect(evidence.locator('blockquote')).to_be_hidden()
            evidence.locator('summary').click()
            expect(evidence.get_by_text('Search snippet',exact=True)).to_be_visible()
            expect(evidence.locator('blockquote')).to_contain_text(NAME)
            expect(evidence.locator('blockquote')).to_contain_text(EMAIL)
            expect(evidence.get_by_role('link',name='Evidence source 1: westhill.example.test (opens in new tab)')).to_have_attribute('href',URL)
            expect(evidence.locator('.live-evidence-fields')).to_contain_text('Email')
            expect(evidence.locator('.live-evidence-fields')).not_to_contain_text('Phone')
            expect(evidence.get_by_text('Excerpts from this search. Saving retains the business details and source links, not these excerpts.',exact=True)).to_be_visible()
            evidence.locator('summary').click()
            assert searches == [QUERY] and providers == ['groq']
            assert len(live_bodies) == 1
            assert live_bodies[0]['query'] == QUERY and live_bodies[0]['limit'] == 50
            assert UUID(live_bodies[0]['request_id']).version == 4
            expect(live.get_by_text('1 of 50 requested leads verified.', exact=True)).to_be_visible()
            assert api.get('/api/companies').json()['total'] == 0

            # Verified evidence reaches the actual downloads. Contact share is explicit.
            exports = live.get_by_role('group', name=re.compile(r'^Export (selected )?live leads$'))
            expect(exports.get_by_label('Include contact details')).not_to_be_visible()
            exports.get_by_role('button',name='Export',exact=True).click()
            csv_file = _download(page, exports, 'Export CSV', '.csv')
            csv_text = csv_file.read_text(encoding='utf-8-sig')
            records = list(csv.DictReader(csv_text.splitlines()))
            assert len(records) == 1
            assert records[0]['business_name'] == NAME and records[0]['source_url'] == URL
            assert 'email' not in records[0]
            assert KEY not in csv_text

            exports.get_by_label('Include contact details').check()
            xlsx = _download(page, exports, 'Export Excel', '.xlsx')
            rows = _workbook_rows(xlsx)
            assert len(rows) == 2
            values = dict(zip(*rows))
            assert values['business_name'] == NAME and values['source_url'] == URL
            assert values['email'] == EMAIL
            assert values.get('phone') in ('', '\\N', None)
            assert KEY not in str(rows)
            assert 'Unsupported fabricated clinic' not in str(rows)

            # Saving is explicit and persists source evidence, not just a screen card.
            live.get_by_role('button', name='Save selected (1)', exact=True).click()
            expect(live.get_by_text('1 lead saved to stored businesses.', exact=True)).to_be_visible()
            stored = api.get('/api/companies', params={'q': NAME}).json()
            assert stored['total'] == 1
            company_id = stored['items'][0]['id']
            company = api.get('/api/companies/' + company_id).json()
            observations = company['source_details']['observations']
            assert any(o['source_url'] == URL and o['live_details']['email'] == EMAIL
                       and o['live_details']['field_sources']['email'] == [URL] for o in observations)
            assert all('evidence' not in o.get('live_details',{}) for o in observations)
            assert not homepage_requests

            prompt.fill('Retry dental clinics')
            live.get_by_role('button', name='Find leads', exact=True).click()
            expect(live.get_by_role('alert')).to_contain_text('rate limit', timeout=20_000)
            expect(live.get_by_text(NAME, exact=False).first).to_be_visible()
            assert KEY not in page.content() and 'private fixture diagnostic' not in page.content()

            # Real user's local search-service problem gets an actionable
            # message in the same Web search view, retaining prior results.
            prompt.fill('Retry web search service')
            live.get_by_role('button', name='Find leads', exact=True).click()
            expect(live.get_by_role('alert')).to_have_text('Search service unavailable. Check that SearXNG is running and its JSON endpoint is enabled.', timeout=20_000)
            expect(live.get_by_role('heading', name=NAME, exact=False)).to_be_visible()
            assert 'fixture local search service unavailable' not in page.content()

            live.get_by_role('button', name='Open saved business', exact=True).click()
            homepage = page.get_by_role('region', name='Homepage check')
            expect(homepage).to_be_visible()
            assert not homepage_requests
            homepage.get_by_role('button', name='Check website', exact=True).click()
            expect(homepage.get_by_text('Check completed', exact=True)).to_be_visible()
            expect(homepage.get_by_text('Meta description', exact=False)).to_be_visible()
            assert homepage_requests == ['https://westhill.example.test/']

            page.goto(BASE + '/?view=discover')
            page.get_by_role('button', name='Saved businesses', exact=True).click()
            expect(page.get_by_role('button', name='Saved businesses', exact=True)).to_have_attribute('aria-pressed','true')
            expect(live).not_to_be_visible()
            expect(page.get_by_role('combobox', name='Search by business, website, industry or location', exact=True)).to_have_count(1)
            field = page.get_by_label('Search by business, website, industry or location')
            field.fill(NAME)
            field.press('Enter')
            expect(page.get_by_text(NAME, exact=True).first).to_be_visible()
            assert api.get('/api/companies', params={'q': NAME}).json()['total'] == 1
            stored_exports = page.get_by_role('group', name='Export displayed businesses', exact=True)
            stored_exports.get_by_role('button',name='Export',exact=True).click()
            stored_exports.get_by_label('Include contact details').check()
            stored_xlsx = _download(page, stored_exports, 'Export Excel', '.xlsx')
            saved_values = dict(zip(*_workbook_rows(stored_xlsx)))
            assert saved_values['business_name'] == NAME and saved_values['email'] == EMAIL
            assert URL in saved_values['source_urls']
            assert KEY not in str(saved_values)
            assert len(providers) == 3 and posts.count('/api/discovery/live') == 3
            assert posts.count('/api/discovery/live/save') == 1
            assert not blocked and not errors
        finally:
            browser.close()
