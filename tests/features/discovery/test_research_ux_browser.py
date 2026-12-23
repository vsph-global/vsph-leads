"""Operator-facing keyboard/focus and responsive gates; no network or provider access."""
import os
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from vsph_leads.db import ROOT

DIST = ROOT / 'frontend' / 'dist'
ORIGIN = 'http://workspace.test'
pytestmark = pytest.mark.skipif(not (DIST / 'index.html').exists(), reason='Build frontend first')


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            yield chromium
        finally:
            chromium.close()


@pytest.fixture
def workspace(browser):
    context = browser.new_context(reduced_motion='reduce', service_workers='block')
    external = []
    writes = []

    def respond(route):
        request = route.request
        url = urlsplit(request.url)
        if url.scheme != 'http' or url.netloc != 'workspace.test':
            external.append(request.url)
            return route.abort()
        if request.method != 'GET':
            writes.append((request.method, url.path))
            return route.abort()
        # Only Knowledge's read-only fixture may hit an API; Discover uses its preview.
        if url.path.startswith('/api/knowledge/'):
            return route.fulfill(json={'items': [], 'limit': 100, 'offset': 0, 'total': 0})
        if url.path.startswith('/api/'):
            return route.fulfill(status=404, json={})
        asset = (DIST / url.path.lstrip('/')).resolve()
        if asset.is_relative_to(DIST.resolve()) and asset.is_file():
            return route.fulfill(path=str(asset))
        if url.path in ('/', '/preview'):
            return route.fulfill(path=str(DIST / 'index.html'))
        return route.fulfill(status=404, body='Not found')

    context.route('**/*', respond)
    page = context.new_page()
    try:
        yield page
    finally:
        context.close()
        assert not external and not writes, (external, writes)


def no_page_overflow(page):
    assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1')


def button(page, name):
    return page.get_by_role('button', name=name, exact=True)


@pytest.mark.parametrize('width,height', [(320, 700), (390, 844), (768, 1024), (1440, 900)])
def test_research_keyboard_and_reflow(workspace, width, height, tmp_path):
    page = workspace
    page.set_viewport_size({'width': width, 'height': height})
    page.goto(ORIGIN + '/preview?view=discover')
    launcher = button(page, 'New research')
    launcher.press('Enter')
    stored_search = page.get_by_label('Search by business, website, industry or location')
    expect(stored_search).to_be_hidden()
    # Preview shares the same direct Web/Saved scope as the live application.
    button(page,'Live discovery').press('Enter')
    live=page.get_by_role('region',name='Live discovery',exact=True)
    expect(live).to_be_visible()
    expect(button(page,'Find leads')).to_be_disabled()
    expect(button(page,'Web search')).to_have_attribute('aria-pressed','true')
    rect=button(page,'Find leads').bounding_box()
    assert rect and rect['y']+rect['height']<=height+1,rect
    page.screenshot(path=str(tmp_path/f'live-{width}.png'))
    no_page_overflow(page)
    button(page,'Saved businesses').press('Enter')
    expect(stored_search).to_be_visible()
    button(page,'New research').press('Enter')
    origin=button(page,'Recorded discovery')
    origin.press('Enter')
    back=button(page,'All research tasks')
    expect(back).to_be_visible()
    no_page_overflow(page)
    back.press('Enter')
    expect(origin).to_be_focused()
    page.keyboard.press('Escape')
    expect(button(page,'New research')).to_be_focused()
    expect(stored_search).to_be_visible()


@pytest.mark.parametrize('width,height', [(390,844),(1440,900)])
def test_populated_readonly_discovery_preview(workspace,width,height,tmp_path):
    page=workspace
    page.set_viewport_size({'width':width,'height':height})
    api_calls=[]
    page.on('request',lambda request:api_calls.append(request.url) if '/api/' in request.url else None)
    page.goto(ORIGIN+'/preview?view=discover')
    stored=page.get_by_role('region',name='Business results',exact=True)
    expect(stored).to_be_visible()
    expect(stored.locator('.result-row')).to_have_count(6)
    expect(button(page,'Saved businesses')).to_have_attribute('aria-pressed','true')
    if width<=600:
        query=page.locator('.discover-query').bounding_box()
        filter_button=button(page,'Filters').bounding_box()
        assert query and filter_button and abs(query['y']-filter_button['y'])<=2
    if width>=1000:
        expect(page.get_by_role('heading',name='Cedar & Vale Dental',exact=True)).to_be_visible()
        assert page.evaluate("document.activeElement.tagName!=='H2'")
    else:
        expect(page.get_by_role('region',name='Business detail',exact=True)).not_to_be_visible()
    expect(stored.get_by_role('button',name='Export',exact=True)).to_be_disabled()
    page.screenshot(path=str(tmp_path/f'saved-{width}.png'))
    button(page,'Web search').click()
    live=page.get_by_role('region',name='Live discovery',exact=True)
    expect(live).to_be_visible()
    cards=live.get_by_role('region',name='Web search results',exact=True)
    expect(cards.locator('.live-card-row')).to_have_count(6)
    expect(live.get_by_text('6 fictional example businesses.',exact=True)).to_be_visible()
    expect(live.get_by_role('button',name='Find leads',exact=True)).to_be_disabled()
    expect(live.get_by_role('button',name='Save selected (6)',exact=True)).to_be_disabled()
    expect(live.get_by_role('button',name='Export',exact=True)).to_be_disabled()
    expect(live.get_by_role('link')).to_have_count(0)
    card=cards.get_by_role('button',name='Cedar & Vale Dental',exact=False)
    card.click()
    expect(live.get_by_role('heading',name='Cedar & Vale Dental',exact=True)).to_be_focused()
    expect(live.get_by_role('region',name='Live business detail',exact=True)).to_be_visible()
    no_page_overflow(page)
    if width<1000:
        live.get_by_role('button',name='Back to results',exact=True).click()
        expect(card).to_be_focused()
    page.screenshot(path=str(tmp_path/f'web-{width}.png'))
    button(page,'Saved businesses').click()
    expect(stored).to_be_visible()
    assert not api_calls,api_calls
    assert page.evaluate('localStorage.length')==0


def test_mobile_workspace_menu_keyboard_on_knowledge(workspace):
    page = workspace
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(ORIGIN + '/?view=knowledge')
    trigger = button(page, 'Open workspace menu')
    expect(trigger).to_have_attribute('aria-expanded', 'false')
    expect(button(page, 'Workspace Overview')).to_be_hidden()
    trigger.press('Enter')
    expect(button(page, 'Close workspace menu')).to_have_attribute('aria-expanded', 'true')
    current = button(page, 'Workspace Knowledge')
    expect(current).to_have_attribute('aria-current', 'page')
    current.focus()
    page.keyboard.press('Escape')
    expect(trigger).to_be_focused()
    expect(current).to_be_hidden()
    category = page.get_by_role('combobox', name='Knowledge category', exact=True)
    expect(category).to_be_visible()
    category.focus()
    expect(category).to_be_focused()
    no_page_overflow(page)


@pytest.mark.parametrize('health_available', [True, False])
def test_settings_health_is_independent_of_backup_and_no_schedules(workspace, health_available):
    page = workspace
    page.set_viewport_size({'width': 390, 'height': 844})
    health = {'status': 'ok', 'checked_at': '2026-01-01T12:00:00Z',
              'checks': [{'name': 'fixture_database', 'status': 'ok', 'detail': 'Healthy fixture'}]}
    operations = []
    def get_status(route):
        if route.request.method != 'GET':
            return route.fallback()
        resource = urlsplit(route.request.url).path.rsplit('/',1)[-1]
        operations.append(resource)
        if resource != 'health':
            return route.fulfill(status=404, json={})
        return route.fulfill(json=health) if health_available else route.fulfill(status=503,json={})
    page.route(ORIGIN + '/api/operations/**', get_status)
    page.goto(ORIGIN + '/?view=settings')
    if health_available:
        diagnostics = page.locator('details.ops-diagnostics')
        expect(diagnostics).to_be_visible(timeout=30_000)
        expect(page.get_by_text('Healthy fixture',exact=True)).to_be_hidden()
        diagnostics.locator('summary').click()
        expect(page.get_by_text('Healthy fixture',exact=True)).to_be_visible()
    else:
        expect(page.get_by_role('alert').filter(has_text='Health check unavailable.')).to_be_visible(timeout=30_000)
        expect(button(page,'Retry status')).to_be_visible()
    expect(button(page,'Backup now')).to_be_hidden()
    page.get_by_text('Backup and restore',exact=True).click()
    expect(button(page,'Backup now')).to_be_enabled()
    expect(button(page,'Validate and stage restore')).to_be_disabled()
    assert 'schedules' not in operations
    no_page_overflow(page)
