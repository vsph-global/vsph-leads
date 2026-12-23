"""Run against the built same-origin UI, using a temporary database and real server."""
import os
import re
from pathlib import Path
import subprocess
import sys
import time

import httpx
from playwright.sync_api import expect, sync_playwright
import pytest

from vsph_leads.db import ROOT


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_discover_browser(tmp_path):
    db = tmp_path / 'browser.sqlite3'
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
    command = [sys.executable, '-m', 'vsph_leads.cli', '--db', str(db)]
    subprocess.run(command + ['init'], env=env, check=True)
    subprocess.run(command + ['import-seed', str(ROOT / 'tests/contracts/seed.json')], env=env, check=True)
    # Use a dedicated test port so an operator's existing workspace is never used.
    port = 18765
    server = subprocess.Popen([sys.executable, '-c',
        'import uvicorn; from pathlib import Path; from vsph_leads.app import create_app; '
        'import sys; uvicorn.run(create_app(Path(sys.argv[1]), 18765), host="127.0.0.1", port=18765, proxy_headers=False)',
        str(db)], env=env)
    base = f'http://127.0.0.1:{port}'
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
                errors, external = [], []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.goto(base+'/?view=discover')
                card = page.get_by_role('button', name='Aster Forge (fictional)', exact=False)
                expect(page.get_by_role('heading', name='What are you looking for?')).to_be_visible()
                expect(card).to_have_count(0)
                canvas = page.get_by_role('region', name='Start discovery')
                expect(canvas.get_by_role('button', name='Find new leads', exact=True)).to_be_visible()
                for idea in ('Dental clinics', 'Software', 'Accounting'):
                    expect(canvas.get_by_role('button', name=idea, exact=True)).to_be_visible()
                expect(canvas.get_by_role('button', name='Dental clinics')).to_have_css('border-radius', '999px')
                expect(canvas.locator('svg[data-icon="arrow"]')).to_have_count(0)
                expect(canvas.get_by_text('Stored search does not perform live discovery.')).to_have_count(0)
                # The assistant is a header control on Discover, not a title bar.
                expect(page.locator('.workspace-topbar')).to_have_count(0)
                expect(page.get_by_role('button',name='Ask AI')).to_be_visible()
                toolbar = page.locator('.discover-search-area')
                surface = page.locator('.workspace-body').evaluate("el => getComputedStyle(el).backgroundColor")
                expect(toolbar).to_have_css('background-color', surface)
                expect(toolbar).to_have_css('border-bottom-width', '0px')
                expect(toolbar).to_have_css('box-shadow', 'none')
                expect(toolbar).to_have_css('position', 'sticky')
                expect(toolbar).to_have_css('top', '0px')
                expect(page.locator('.discover-query')).to_have_css('background-color', 'rgb(255, 255, 255)')
                smooth_corners = page.evaluate("CSS.supports('corner-shape', 'squircle')")
                if smooth_corners:
                    expect(page.locator('.discover-query')).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                    expect(page.get_by_role('button', name='New research')).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                    expect(canvas.get_by_role('button', name='Dental clinics')).to_have_css('corner-shape', re.compile(r'^(?:round|superellipse\(1\))$'))
                page.get_by_label('Search by business, website, industry or location').click()
                page.get_by_role('button', name='Browse all stored businesses').click()
                expect(card).to_be_visible()
                if smooth_corners:
                    expect(page.locator('.discover-workspace')).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                    expect(card.locator('.business-avatar')).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                    shape = page.locator('.discover-check-shape').first
                    expect(shape).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                    checkbox = page.locator('.compare-select').first
                    checkbox.check()
                    expect(shape).to_have_css('corner-shape', re.compile(r'^(?:round|superellipse\(1\))$'))
                    expect(shape).to_have_css('border-radius', '50%')
                    checkbox.uncheck()
                    expect(shape).to_have_css('corner-shape', re.compile(r'^(?:squircle|superellipse\(2\))$'))
                results_panel = page.get_by_role('region', name='Business results')
                expect(results_panel).to_have_css('border-radius', '16px')
                initial_panel = results_panel.bounding_box()
                assert 340 <= initial_panel['width'] <= 441
                card.focus(); page.keyboard.press('Enter')
                expect(page.get_by_role('heading', name='Aster Forge (fictional)')).to_be_focused()
                detail_panel = page.get_by_role('region', name='Business detail')
                viewport = page.locator('.discover-dossier-viewport')
                expect(viewport).to_have_attribute('data-open', 'true')
                expect(detail_panel).to_have_css('clip-path', 'none')
                page.wait_for_function("""() => {
                    const s=getComputedStyle(document.querySelector('#discover-detail-panel'));
                    return s.opacity==='1' && new DOMMatrixReadOnly(s.transform).m41===0;
                }""")
                expect(detail_panel).to_have_css('border-radius', '16px')
                opened_panel = results_panel.bounding_box()
                assert abs(opened_panel['width'] - initial_panel['width']) <= 1
                assert abs(opened_panel['x'] - initial_panel['x']) <= 1
                assert detail_panel.bounding_box()['x'] >= opened_panel['x'] + opened_panel['width'] + 11
                splitter = page.get_by_role('separator', name='Resize results and business detail')
                expect(splitter).to_be_visible()
                splitter.focus()
                splitter.press('ArrowRight')
                assert abs(results_panel.bounding_box()['width'] - opened_panel['width'] - 16) <= 2
                splitter.press('Home')
                assert abs(results_panel.bounding_box()['width'] - 300) <= 1
                grip = splitter.bounding_box()
                page.mouse.move(grip['x'] + grip['width']/2, grip['y'] + grip['height']/2)
                page.mouse.down()
                page.mouse.move(grip['x'] + grip['width']/2 + 80, grip['y'] + grip['height']/2, steps=5)
                page.mouse.up()
                assert abs(results_panel.bounding_box()['width'] - 380) <= 2
                splitter.dblclick()
                assert abs(results_panel.bounding_box()['width'] - initial_panel['width']) <= 1
                expect(page.get_by_text('Synthetic operator fixture', exact=True)).to_be_visible()
                # Close and reopen within one transition; the shell must not snap or remount.
                assert page.evaluate("""async () => {
                    const panel=document.querySelector('#discover-detail-panel');
                    const rail=document.querySelector('#discover-results-panel');
                    const before=rail.getBoundingClientRect();
                    const viewport=panel.parentElement;
                    const waitOpen=value=>new Promise((resolve,reject)=>{
                        if(viewport.dataset.open===value){resolve();return;}
                        const observer=new MutationObserver(()=>{
                            if(viewport.dataset.open===value){observer.disconnect();clearTimeout(timer);resolve();}
                        });
                        const timer=setTimeout(()=>{observer.disconnect();reject(new Error('Dossier did not change state'));},1000);
                        observer.observe(viewport,{attributes:true,attributeFilter:['data-open']});
                    });
                    panel.querySelector('.profile-back').click();
                    await waitOpen('false');
                    const retained=panel.textContent.includes('Aster Forge (fictional)');
                    const inert=viewport.inert;
                    rail.querySelector('.company-card').click();
                    await waitOpen('true');
                    const after=rail.getBoundingClientRect();
                    return retained && inert && panel===document.querySelector('#discover-detail-panel')
                      && Math.abs(before.x-after.x)<1 && Math.abs(before.width-after.width)<1;
                }""")
                expect(viewport).to_have_attribute('data-open','true')
                expect(detail_panel.get_by_role('heading', name='Aster Forge (fictional)')).to_be_focused()
                page.emulate_media(reduced_motion='reduce')
                expect(detail_panel).to_have_css('transition-duration', '0s')
                page.get_by_role('button', name='Back to results').click()
                expect(card).to_be_focused()
                expect(splitter).to_have_count(0)
                expect(viewport).to_have_attribute('data-open','false')
                expect(viewport).to_have_attribute('inert','')
                expect(detail_panel).not_to_be_visible()
                page.get_by_label('Search by business, website, industry or location').fill('absent')
                page.get_by_role('button', name='Search', exact=True).click()
                expect(page.get_by_text('No matching businesses')).to_be_visible()
                page.get_by_role('button', name='Clear search', exact=True).click()
                expect(card).to_have_count(0)
                expect(page.get_by_role('heading', name='What are you looking for?')).to_be_visible()
                page.get_by_label('Search by business, website, industry or location').fill('Aster')
                page.get_by_role('button', name='Search', exact=True).click()
                expect(card).to_be_visible()
                page.set_viewport_size({'width': 390, 'height': 844})
                expect(toolbar).to_have_css('background-color', surface)
                expect(toolbar).to_have_css('border-bottom-width', '0px')
                expect(toolbar).to_have_css('position', 'sticky')
                card.click()
                expect(splitter).not_to_be_visible()
                expect(page.get_by_role('region', name='Business results')).not_to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.get_by_role('button', name='Back to results').click()
                expect(card).to_be_focused()
                page.reload(); expect(card).to_be_visible()
                page.route('**/api/search?*', lambda route: route.abort())
                page.get_by_role('button', name='Search', exact=True).click()
                expect(page.get_by_role('alert')).to_be_visible()
                assert not errors, errors
                assert not external, external
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
