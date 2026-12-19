"""Production integration regression: synthetic DB only, no external work."""
from contextlib import closing
import json
import os
import sqlite3
import subprocess
import sys
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize

BASE = 'http://127.0.0.1:18770'
PATH = '/api/research-skills'
SEED = json.loads((ROOT / 'tests/contracts/seed.json').read_text(encoding='utf-8'))


def integrated_app(db):
    app = create_app(db, 18770)
    assert any(getattr(route, 'path', None) == PATH for route in app.routes), 'Production skill router must be registered'
    return app


def snapshot(db):
    with closing(sqlite3.connect(db)) as connection:
        return tuple(connection.iterdump())


def test_skill_draft_production_api(tmp_path):
    db = tmp_path / 'skill-draft.sqlite3'
    initialize(db)
    app = integrated_app(db)
    with TestClient(app, base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        created = client.post('/api/companies/import', json=SEED, headers=headers)
        assert created.status_code == 200
        company = created.json()['business']
        before = snapshot(db)
        assert client.get(PATH).status_code == 200
        assert client.get(PATH, headers={'Host': 'evil.test'}).status_code == 403
        assert client.get(PATH, headers={'Origin': 'https://evil.test'}).status_code == 403
        assert client.get('/?utm_source=chatgpt.com', headers={'Sec-Fetch-Site': 'cross-site'}).status_code == 403
        assert client.get(PATH, headers={'Sec-Fetch-Site': 'none'}).status_code == 200
        draft = {'schema_version': 1, 'skill_id': 'website_audit', 'skill_version': 1,
                 'inputs': {'company_id': company['id']}}
        assert client.post(PATH + '/preview', json=draft).status_code == 403
        assert client.post(PATH + '/preview', json=draft, headers={**headers, 'X-CSRF-Token': 'bad'}).status_code == 403
        response = client.post(PATH + '/preview', json=draft, headers=headers)
        assert response.status_code == 200
        plan = response.json()
        assert plan['valid'] and plan['stored_target']['company_id'] == company['id']
        assert plan['stored_target']['website_url'] == company['website_url']
        assert not plan['execution_eligible'] and plan['authorized_external_requests'] == 0
        assert plan['authorized_model_calls'] == 0
        assert client.get(f"/api/companies/{company['id']}/audits").json()['total'] == 0
        assert client.post(PATH + '/preview', json={**draft, 'inputs': {'company_id': 'missing'}}, headers=headers).json()['valid'] is False
        assert client.post(PATH + '/preview', json={**draft, 'inputs': {'company_id': company['id'], 'website_url': 'https://unapproved.test/'}}, headers=headers).json()['valid'] is False
        assert client.get('/api/companies/' + company['id']).json() == company
        assert snapshot(db) == before


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_skill_draft_production_browser(tmp_path):
    db = tmp_path / 'skill-browser.sqlite3'
    initialize(db)
    app = integrated_app(db)
    with TestClient(app, base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        response = client.post('/api/companies/import', json=SEED, headers=headers)
        assert response.status_code == 200
        company = response.json()['business']
    before = snapshot(db)
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; '
        'import sys; uvicorn.run(create_app(Path(sys.argv[1]), 18770), host="127.0.0.1", port=18770, proxy_headers=False)',
        str(db)], env=env)
    try:
        for _ in range(100):
            assert server.poll() is None, 'Test server exited'
            try:
                if httpx.get(BASE + PATH, timeout=0.2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        else:
            pytest.fail('Test server not ready')
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 1440, 'height': 900})
                errors, external, writes = [], [], []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(BASE + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method not in ('GET', 'HEAD') else None)
                page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(BASE + '/') else route.abort())
                # Deliberately return an old response even after AbortController aborts,
                # so the component's request identity guard is exercised.
                page.add_init_script("""
                    const originalFetch = window.fetch.bind(window);
                    window.holdPreview = false;
                    window.fetch = async (url, init) => {
                        if (url === '/api/research-skills/preview' && window.holdPreview) {
                            const result = await originalFetch(url, {...init, signal: undefined});
                            // Buffer JSON before holding the response so the release
                            // does not depend on a later network/body-read event.
                            const payload = await result.json();
                            result.json = async () => payload;
                            await new Promise(resolve => {
                                window.releasePreview = resolve;
                                document.documentElement.setAttribute('data-test-preview', 'held');
                            });
                            return result;
                        }
                        return originalFetch(url, init);
                    };
                """)
                page.goto(BASE + '/?q=Aster')
                card = page.get_by_role('button', name=SEED['business_name'], exact=False)
                expect(card).to_be_enabled()
                card.click()
                profile = page.get_by_role('region', name='Business detail')
                expect(profile.get_by_role('heading', name=SEED['business_name'])).to_be_visible()
                saved_url = page.url
                profile.get_by_role('button', name='Research business', exact=True).click()
                launcher = page.get_by_role('region', name='Research skills')
                trigger = launcher.get_by_role('button', name='Business discovery', exact=True)
                expect(trigger).to_be_visible()
                expect(launcher.get_by_role('region', name='Effective research plan')).to_have_count(0)
                trigger.focus()
                page.keyboard.press('Enter')
                expect(launcher.get_by_role('heading', name='Business discovery')).to_be_focused()
                assert not writes
                submit = launcher.get_by_role('button', name='Preview effective plan')
                submit.click()
                expect(launcher.get_by_text('Configuration needs revision')).to_be_visible()
                query = launcher.get_by_label('Research query (required)')
                query.fill(' Forge ')
                submit.click()
                expect(launcher.get_by_text('Valid configuration · execution unavailable')).to_be_visible()
                expect(launcher.get_by_role('button', name='Start research (unavailable)')).to_have_count(0)
                expect(launcher.get_by_text('forge', exact=True)).to_be_visible()
                page.screenshot(path=str(tmp_path / 'desktop-plan.png'), full_page=True)
                # An old discovery result must not appear beneath Website audit.
                page.evaluate('window.holdPreview = true')
                submit.click()
                # Locator assertions poll without evaluating a JS string under CSP.
                expect(page.locator('html')).to_have_attribute('data-test-preview', 'held')
                launcher.get_by_role('button', name='All tasks', exact=True).click()
                launcher.get_by_role('button', name='Website audit', exact=True).click()
                page.evaluate("""async () => {
                    window.holdPreview = false;
                    window.releasePreview();
                    // Let the buffered response and React updates settle before
                    // checking that the superseded preview cannot reappear.
                    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                }""")
                expect(launcher.get_by_role('region', name='Effective research plan')).to_have_count(0)
                expect(launcher.get_by_text(SEED['business_name'], exact=True)).to_be_visible()
                launcher.get_by_text('Enter business ID', exact=True).click()
                expect(launcher.get_by_label('Stored company ID (required)')).to_have_value(company['id'])
                launcher.get_by_text('Enter business ID', exact=True).click()
                submit.click()
                expect(launcher.get_by_text('Website identity is not verified', exact=False)).to_be_visible()
                expect(launcher.get_by_text('Stored website:', exact=False)).to_be_visible()
                launcher.get_by_role('button', name='All tasks', exact=True).click()
                trigger.click()
                expect(query).to_have_value(' Forge ')
                expect(launcher.get_by_role('region', name='Effective research plan')).to_have_count(0)
                page.set_viewport_size({'width': 390, 'height': 844})
                submit.click()
                expect(launcher.get_by_text('Valid configuration · execution unavailable')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path / 'narrow-plan.png'), full_page=True)
                page.keyboard.press('Escape')
                expect(trigger).to_be_focused()
                expect(launcher.get_by_role('heading', name='Business discovery')).to_have_count(0)
                page.get_by_role('button', name='Close research', exact=True).click()
                expect(profile.get_by_role('heading', name=SEED['business_name'])).to_be_visible()
                assert page.url == saved_url
                expect(page.get_by_label('Search by business, website, industry or location')).to_have_value('Aster')
                assert not errors and not external
                assert writes and all(url == BASE + PATH + '/preview' for url in writes)
            finally:
                browser.close()
        assert snapshot(db) == before
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
