"""Responsive/semantic smoke checks based on local Impeccable and WCAG playbooks.

These are intentionally measurable checks, not a claim of full WCAG compliance
or a replacement for visual/assistive-technology testing.
"""
import os
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
import pytest

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:8765'
pytestmark = pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(),
                                reason='Build frontend first')


def test_responsive_workspace_semantics(tmp_path):
    db = tmp_path / 'quality.db'
    initialize(db)
    with TestClient(create_app(db, 8765), base_url=BASE,
                    client=('127.0.0.1', 52000)) as api, sync_playwright() as p:
        headers = {'Origin': BASE, 'X-CSRF-Token': api.get('/api/session').json()['csrf_token']}
        seed = api.post('/api/companies/import', headers=headers, json={
            'business_name': 'Sample business with a deliberately very long title for responsive checks',
            'website_url': 'https://example.test/a-deliberately-long-website-path-to-wrap',
            'city': 'Sample City',
        })
        assert seed.is_success
        company = seed.json()['business']['id']
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        context = browser.new_context(reduced_motion='reduce')
        errors, external = [], []

        def dispatch(route):
            request = route.request
            if not request.url.startswith(BASE + '/'):
                external.append(request.url)
                return route.abort()
            url = urlsplit(request.url)
            path = url.path + ('?' + url.query if url.query else '')
            allowed = {k: v for k, v in request.all_headers().items()
                       if k in ('content-type', 'origin', 'sec-fetch-site', 'x-csrf-token')}
            response = api.request(request.method, path, headers=allowed, content=request.post_data_buffer)
            return route.fulfill(status=response.status_code, body=response.content,
                                 content_type=response.headers.get('content-type', 'application/octet-stream'))

        context.route('**/*', dispatch)
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        surfaces = [
            ('Overview', '/?view=overview'), ('Discover', '/?view=discover'),
            ('Discover', '/?view=discover&q='),
            ('Knowledge', '/?view=knowledge'), ('Settings', '/?view=settings'),
            ('Discover', '/?view=discover&company=' + company),
            ('Overview', '/preview'), ('Discover', '/preview?view=discover'),
        ]
        try:
            for width in (320, 390, 768, 1440):
                for heading, path in surfaces:
                    label = f'{width}px {path}'
                    page.set_viewport_size({'width': width, 'height': 900})
                    page.goto(BASE + path, wait_until='networkidle')
                    expect(page.get_by_role('heading', level=1, name=heading, exact=True)).to_have_count(1)
                    expect(page.get_by_role('main')).to_have_count(1)
                    if path == '/?view=discover':
                        expect(page.get_by_role('button', name='Web search', exact=True)).to_have_attribute('aria-pressed','true')
                        expect(page.get_by_role('region', name='Live discovery', exact=True)).to_be_visible()
                        expect(page.get_by_role('textbox')).to_have_count(1)
                        expect(page.get_by_role('button', name='Close research', exact=True)).to_have_count(0)
                    if path == '/?view=discover&q=':
                        expect(page.get_by_role('button', name='Saved businesses', exact=True)).to_have_attribute('aria-pressed','true')
                    if '&company=' in path:
                        expect(page.get_by_role('button', name='Ask AI', exact=True)).to_be_visible()
                    result = page.evaluate("""() => {
                        const visible = e => {
                          const r = e.getBoundingClientRect(), style = getComputedStyle(e);
                          return r.width > 0 && r.height > 0 && style.display !== 'none'
                            && style.visibility !== 'hidden' && !e.closest('[hidden],[aria-hidden=true]');
                        };
                        const controls = [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea')]
                          .filter(e => visible(e) && !e.disabled);
                        const named = e => Boolean(e.innerText?.trim() || e.getAttribute('aria-label')
                          || e.getAttribute('aria-labelledby') || e.labels?.length || e.alt || (e.type === 'submit' && e.value));
                        const ids = [...document.querySelectorAll('[id]')].map(e => e.id);
                        return {
                            overflow: document.documentElement.scrollWidth - innerWidth,
                            nameless: controls.filter(e => !named(e)).map(e => e.outerHTML.slice(0, 120)),
                            duplicateIds: ids.filter((id, i) => ids.indexOf(id) !== i),
                            missingAlt: [...document.querySelectorAll('img:not([alt])')].filter(visible).length,
                        };
                    }""")
                    assert result == {'overflow': 0, 'nameless': [], 'duplicateIds': [], 'missingAlt': 0}, (label, result)
                    page.keyboard.press('Tab')
                    assert page.evaluate("""() => {
                        const e = document.activeElement, r = e?.getBoundingClientRect();
                        return e && e !== document.body && r.width > 0 && r.height > 0;
                    }"""), label
            assert not external and not errors
        finally:
            context.close()
            browser.close()
