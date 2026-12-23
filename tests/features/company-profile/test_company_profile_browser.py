"""Real loopback profile journey; only synthetic data and an isolated database."""
import json
import os
import subprocess
import sys
import time
from urllib.parse import urlencode

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_company_profile_journey(tmp_path):
    db = tmp_path / 'profile-browser.sqlite3'
    initialize(db)
    base = 'http://127.0.0.1:18767'
    seed = json.loads((ROOT / 'tests/contracts/seed.json').read_text())
    with TestClient(create_app(db, 18767), base_url=base) as client:
        headers = {'Origin': base, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        response = client.post('/api/companies/import', json=seed, headers=headers)
        assert response.status_code == 200
        company = response.json()['business']
        for i in range(28):
            response = client.post('/api/companies/import', json={'business_name': f'Aster Sample {i:02}'}, headers=headers)
            assert response.status_code == 200
        for query in ('forge', 'forge refresh'):
            response = client.post('/api/companies/discover', json={'source_id': 'synthetic_directory_v1',
                'query': query, 'confirmed': True}, headers=headers)
            assert response.status_code == 200
        recorded_id = json.loads((ROOT / 'tests/features/discovery/fixtures/recorded-company.json').read_text())['id']
        recorded = client.get('/api/companies/' + recorded_id).json()
        assert recorded['source_details']['website_resolution'] == 'ambiguous'
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; '
        'import sys; uvicorn.run(create_app(Path(sys.argv[1]), 18767), host="127.0.0.1", port=18767, proxy_headers=False)',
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
                page = browser.new_page(viewport={'width': 1440, 'height': 900})
                errors, external, writes = [], [], []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method not in ('GET', 'HEAD') else None)
                page.goto(base + '/?q=Aster')
                card = page.get_by_role('button', name='Aster Forge (fictional)', exact=False)
                expect(card).to_be_enabled()
                card.focus()
                with page.expect_request(lambda r: r.url == base + '/api/companies/' + company['id'] and r.method == 'GET'):
                    page.keyboard.press('Enter')
                detail = page.get_by_role('region', name='Business detail')
                expect(detail.get_by_role('heading', name=seed['business_name'])).to_be_focused()
                dossier = detail.get_by_role('group', name='Dossier section')
                expect(dossier.get_by_role('button', name='Operations', exact=True)).to_have_count(0)
                expect(dossier.get_by_role('button', name='Settings', exact=True)).to_have_count(0)
                expect(detail.get_by_role('button', name='Backup now')).to_have_count(0)
                expect(page.get_by_role('button', name='Workspace Settings')).to_be_visible()
                detail.get_by_text('Record details', exact=True).click()
                expect(detail.get_by_text(company['id'], exact=True)).to_be_visible()
                detail.get_by_text('Record details', exact=True).click()
                expect(detail.get_by_text('Synthetic operator fixture', exact=True)).to_be_visible()
                detail.get_by_role('button', name='Evidence', exact=True).click()
                detail.locator('.profile-source').first.locator(':scope > summary').click()
                expect(detail.get_by_text(company['evidence'][0]['id'], exact=True)).to_be_visible()
                expect(detail.get_by_text(seed['source_url'], exact=True)).to_be_visible()
                assert detail.get_by_role('link').count() == 0
                page.screenshot(path=str(tmp_path / 'desktop-evidence.png'))
                detail.get_by_role('button', name='History', exact=True).click()
                expect(detail.get_by_text('Seed observation recorded')).to_have_count(1)
                detail.get_by_role('button', name='Back to results').click()
                expect(card).to_be_focused()
                page.go_forward()
                expect(detail.get_by_role('heading', name=seed['business_name'])).to_be_visible()
                page.reload()
                expect(detail).not_to_be_visible()
                assert 'company=' not in page.url
                page.go_back()
                expect(card).to_be_focused()
                page.set_viewport_size({'width': 390, 'height': 844})
                page.get_by_role('button', name='Next', exact=True).click()
                last = page.get_by_role('button', name='Aster Sample 27', exact=False)
                expect(last).to_be_enabled()
                last.focus()
                last.scroll_into_view_if_needed()
                before = page.evaluate('scrollY')
                page.keyboard.press('Enter')
                expect(page.get_by_role('region', name='Business results')).not_to_be_visible()
                expect(detail.get_by_role('heading', name='Aster Sample 27')).to_be_focused()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path / 'narrow-overview.png'))
                detail.get_by_role('button', name='Back to results').click()
                expect(last).to_be_focused()
                assert abs(page.evaluate('scrollY') - before) <= 2
                expect(page.get_by_text('26–29 of 29', exact=True)).to_be_visible()
                expect(page.get_by_label('Search by business, website, industry or location')).to_have_value('Aster')
                page.goto(base + '/?' + urlencode({'q':'Aster', 'offset':25, 'company':company['id']}))
                expect(detail.get_by_role('heading', name=seed['business_name'])).to_be_visible()
                detail.get_by_role('button', name='Back to results').click()
                expect(page.get_by_text('26–29 of 29', exact=True)).to_be_visible()
                # Recorded observations are distinct from seed evidence and preserve ambiguity.
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.goto(base + '/?company=' + recorded_id)
                expect(detail.get_by_role('heading', name=recorded['business_name'])).to_be_visible()
                expect(detail.locator('.profile-status')).to_contain_text('Conflicting website hints · ambiguous')
                expect(detail.locator('.profile-status').get_by_text('Identity ambiguous', exact=True)).to_be_visible()
                detail.get_by_role('button', name='Evidence', exact=True).click()
                obs = recorded['source_details']['observations']
                for source in detail.locator('.profile-source').all():
                    source.locator(':scope > summary').click()
                    expect(source.get_by_text('Observed business name',exact=True)).to_be_visible()
                    technical = source.locator('.profile-source-provenance')
                    expect(technical).not_to_have_attribute('open', '')
                    technical.locator(':scope > summary').click()
                for o in obs:
                    expect(detail.get_by_text(o['id'], exact=True)).to_be_visible()
                expect(detail.get_by_text('Unverified recorded observation', exact=True)).to_have_count(len(obs))
                assert detail.get_by_role('link').count() == 0
                page.screenshot(path=str(tmp_path / 'recorded-provenance.png'))
                detail.get_by_role('button', name='History', exact=True).click()
                expect(detail.get_by_text('Source observation recorded', exact=True)).to_have_count(len(obs))
                dates = detail.locator('ol time').evaluate_all('(els) => els.map(el => el.dateTime)')
                assert dates == sorted(dates, reverse=True)
                page.goto(base + '/?company=')
                expect(detail.get_by_role('alert')).to_contain_text('missing or invalid')
                page.goto(base + '/?company=missing')
                expect(detail.get_by_role('alert')).to_contain_text('could not be found')
                foreign = json.loads(json.dumps(recorded))
                foreign['source_details']['observations'][0]['company_id'] = 'foreign-company'
                route = '**/api/companies/' + recorded_id
                page.route(route, lambda request: request.fulfill(json=foreign))
                page.goto(base + '/?company=' + recorded_id)
                expect(detail.get_by_role('alert')).to_contain_text('invalid or unsupported')
                expect(detail.get_by_text(obs[0]['id'], exact=True)).to_have_count(0)
                page.unroute(route)
                page.route(route, lambda request: request.abort())
                detail.get_by_role('button', name='Retry').click()
                expect(detail.get_by_role('alert')).to_contain_text('could not be loaded')
                assert not errors, errors
                assert not external, external
                assert not writes, writes
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
