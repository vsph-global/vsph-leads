"""Built Discover UI -> same-origin API -> Hardik's runtime; no external services."""
from contextlib import contextmanager
import os
import socket
from threading import Event, Thread
import time

from playwright.sync_api import expect, sync_playwright
import pytest
import uvicorn
from uuid import UUID

from vsph_leads.agent_runtime.contracts import ActionProposal, ModelResponse, ProviderError
from vsph_leads.app import create_app
from vsph_leads.db import ROOT, initialize


@contextmanager
def local_workspace(db):
    initialize(db)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(db, port), log_level='error', proxy_headers=False))
        thread = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 60
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline, 'Local workspace failed to start'
                time.sleep(0.03)
            yield f'http://127.0.0.1:{port}'
        finally:
            server.should_exit = True
            thread.join(timeout=10)


@pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')
def test_live_research_browser(tmp_path, monkeypatch):
    query = 'Dental offices in Sample City'
    name, url = 'North Loop Sample Dental', 'https://north-loop.example.test/about'
    server_env = {
        'GROQ_MODEL': 'fixture-model',
    }
    monkeypatch.setattr('vsph_leads.agent_runtime.live._env', lambda: server_env)
    searches = []
    provider_calls = []
    finish_request=Event()
    entered_request=Event()
    failures=['HTTP 429: placeholder provider detail','HTTP 401: placeholder provider detail','HTTP 404: placeholder provider detail','HTTP 400: placeholder provider detail','TimeoutError']

    class FixtureProvider:
        model = 'fixture-model'
        searched = False

        def complete(self, request):
            entered_request.set()
            assert finish_request.wait(20), 'Fixture request was not released'
            if 1 < len(provider_calls) <= 6:
                raise ProviderError(failures[len(provider_calls)-2])
            if not self.searched:
                self.searched = True
                return ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': query})])
            return ModelResponse(final={'leads': [
                {'name': name, 'source_url': url, 'location': 'Sample City'},
                {'name': 'Unsupported lead', 'source_url': 'https://unsupported.example.test/'},
            ]})

    def build_fixture(provider, env, *, mode, model=None):
        provider_calls.append((provider, mode))
        return FixtureProvider()

    def offline_search(self, search_query, limit=15):
        searches.append(search_query)
        return [{'rank': 1, 'title': name, 'url': url, 'snippet': name + ', Sample City. <img src=x onerror=window.evidenceInjected=true> ' + 'Public directory listing. ' * 24}]

    monkeypatch.setattr('vsph_leads.agent_runtime.providers.build_provider', build_fixture)
    monkeypatch.setattr('vsph_leads.agent_runtime.search.SearxngSearch.search', offline_search)

    with local_workspace(tmp_path / 'ui.sqlite') as base, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page = browser.new_page(reduced_motion='reduce')
            posts = []
            cancels=[]
            page.on('request', lambda req: posts.append(req) if req.method == 'POST' and req.url == base + '/api/discovery/live' else cancels.append(req) if req.method=='POST' and req.url==base+'/api/discovery/live/cancel' else None)
            page.goto(base + '/?view=discover')
            # Bare Discover is direct live search; one visible input, no setup/back screen.
            expect(page.get_by_role('region',name='Live discovery',exact=True)).to_be_visible()
            expect(page.get_by_role('button',name='Web search',exact=True)).to_have_attribute('aria-pressed','true')
            expect(page.locator('#query:visible,#live-discovery-query:visible')).to_have_count(1)
            assert page.evaluate("document.querySelector('#live-discovery-query').compareDocumentPosition(document.querySelector('.discover-scope-tabs')) & Node.DOCUMENT_POSITION_FOLLOWING")
            assert page.locator('#live-discovery-query').bounding_box()['y'] < page.locator('.discover-scope-tabs').bounding_box()['y'] < page.locator('.live-filter-chips').bounding_box()['y']
            page.screenshot(path=str(tmp_path/'live-search-desktop.png'))
            expect(page.get_by_role('button',name='Close research',exact=True)).to_have_count(0)
            assert posts == [] and provider_calls == []
            # A saved-business lookup must not create a provider job.
            page.get_by_role('button',name='Saved businesses',exact=True).click()
            expect(page.locator('#query:visible,#live-discovery-query:visible')).to_have_count(1)
            field = page.get_by_label('Search by business, website, industry or location')
            assert field.bounding_box()['y'] < page.locator('.discover-scope-tabs').bounding_box()['y']
            expect(page.get_by_role('button',name='Saved businesses',exact=True)).to_be_focused()
            field.fill(query)
            field.press('Enter')
            expect(page.get_by_role('heading', name='No matching businesses')).to_be_visible()
            assert posts == [] and provider_calls == []

            # No-match -> web preserves the draft without calling a provider.
            empty_cta = page.get_by_role('button', name='Research this query on the web', exact=True)
            empty_cta.click()
            expect(page.get_by_label('Research query', exact=True)).to_have_value(query)
            expect(page.get_by_role('button',name='Web search',exact=True)).to_have_attribute('aria-pressed','true')
            assert posts == [] and provider_calls == []
            page.get_by_role('button', name='Saved businesses', exact=True).click()
            expect(empty_cta).to_be_visible()
            # A broken legacy tool registry must not hide the separate live engine.
            page.route('**/api/research-skills', lambda route: route.fulfill(status=503, body='Unavailable'))
            page.reload()

            def open_live():
                page.get_by_role('button', name='Web search', exact=True).click()

            open_live()
            expect(page.get_by_text('Configure a provider and model to start live discovery.', exact=True)).to_be_visible()
            expect(page.get_by_role('button', name='Find leads', exact=True)).to_be_disabled()
            page.get_by_label('Research query',exact=True).fill(query)
            page.get_by_role('button',name='Find leads',exact=True).click()
            expect(page.get_by_role('alert')).to_have_text('Configure a provider and model to start live discovery.')
            assert posts == [] and provider_calls == []
            server_env['GROQ_API_KEY'] = 'offline-test-key'
            page.get_by_role('button', name='Retry connection', exact=True).click()
            expect(page.get_by_text('Provider ready · Groq', exact=True)).to_have_count(0)
            expect(page.get_by_role('button',name='Open provider settings',exact=True)).to_have_count(0)
            expect(page.get_by_role('alert')).to_have_count(0)
            page.unroute('**/api/research-skills')
            live = page.get_by_role('region', name='Live discovery', exact=True)
            prompt = live.get_by_label('Research query', exact=True)
            run = live.get_by_role('button', name='Find leads', exact=True)
            prompt.fill(query)
            count=live.get_by_label('Target number of leads',exact=True)
            expect(count).to_have_value('25')
            count.select_option('50')
            run.click()
            pending=live.locator('.ui-tlc')
            expect(pending).to_be_visible()
            expect(pending).to_have_attribute('role','status')
            expect(pending).to_contain_text('Searching public sources…')
            expect(pending).to_have_css('display','inline-flex')
            expect(pending.locator('.ui-tlc__spinner line').first).to_have_css('animation-iteration-count','1')
            page.wait_for_function("getComputedStyle(document.querySelector('.ui-tlc__shine'),'::after').display==='none'")
            finish_request.set()
            expect(live.get_by_role('heading',name=name,exact=True)).to_be_visible()
            expect(live.get_by_role('region',name='Web search results',exact=True)).to_be_visible()
            expect(live.get_by_text('1 of 50 requested leads verified.',exact=False)).to_be_visible()
            explanation=live.locator('.live-partial-info')
            explanation.locator('summary').click()
            expect(explanation.get_by_text('2 proposed by the model',exact=False)).to_be_visible()
            expect(explanation.get_by_text('1 supported by sources',exact=False)).to_be_visible()
            expect(explanation.get_by_text('1 excluded',exact=False)).to_be_visible()
            expect(explanation.get_by_text('More businesses may exist.',exact=False)).to_be_visible()
            expect(pending).to_have_count(0)
            expect(live.get_by_role('link', name='Source: north-loop.example.test for '+name+' (opens in new tab)', exact=True)).to_have_attribute('href', url)
            expect(page.get_by_text('Unsupported lead', exact=True)).to_have_count(0)
            expect(live.get_by_role('link', name='Location evidence 1 (opens in new tab)', exact=True)).to_have_attribute('href',url)
            expect(live.get_by_role('region',name='Web search results').get_by_text('1 source',exact=True)).to_be_visible()
            evidence=live.locator('.live-evidence')
            summary=evidence.locator(':scope > summary')
            expect(summary).to_have_text('Source evidence · 1 excerpt')
            expect(evidence.locator('blockquote')).not_to_be_visible()
            summary.focus()
            summary.press('Enter')
            expect(evidence).to_have_attribute('open','')
            expect(evidence.get_by_text('Search snippet',exact=True)).to_be_visible()
            expect(evidence.get_by_role('link',name='Evidence source 1: north-loop.example.test (opens in new tab)',exact=True)).to_have_attribute('href',url)
            expect(evidence.locator('blockquote')).to_contain_text(name+', Sample City.')
            assert len(evidence.locator('blockquote').inner_text()) <= 360
            expect(evidence.get_by_text('Source supports:',exact=False)).to_contain_text('Location')
            expect(evidence.get_by_text('Saving retains the business details and source links, not these excerpts.',exact=False)).to_be_visible()
            expect(evidence.locator('img,script')).to_have_count(0)
            assert page.evaluate('window.evidenceInjected') is None
            page.screenshot(path=str(tmp_path/'source-evidence-desktop.png'))
            summary.press('Space')
            expect(evidence.locator('blockquote')).not_to_be_visible()
            sort=live.get_by_label('Order by')
            expect(sort).to_have_css('border-radius','8px')
            sort.select_option('readiness')
            select_all=live.get_by_role('checkbox',name='Select all visible unsaved leads',exact=True)
            expect(select_all).to_be_checked()
            select_all.uncheck()
            expect(live.get_by_role('button',name='Save selected (0)',exact=True)).to_be_disabled()
            expect(live.get_by_role('group',name='Export live leads',exact=True)).to_be_visible()
            select_all.check()
            expect(live.get_by_role('group',name='Export selected live leads',exact=True)).to_be_visible()
            expect(live.get_by_label('Order by').locator('option:checked')).to_have_text('Most details first')

            export=live.get_by_role('button',name='Export',exact=True)
            expect(export).to_have_attribute('aria-expanded','false')
            export.focus()
            export.press('Enter')
            contact=live.get_by_role('checkbox',name='Include contact details')
            expect(contact).not_to_be_checked()
            contact.check()
            contact.press('Escape')
            expect(export).to_be_focused()
            expect(contact).not_to_be_visible()
            export.press('Space')
            expect(contact).not_to_be_checked()
            export.press('Escape')
            page.screenshot(path=str(tmp_path/'distill-desktop.png'))
            assert searches == [query] and provider_calls == [('groq', 'native')]
            assert len(posts) == 1
            first_body=posts[0].post_data_json
            assert first_body['query']==query and first_body['limit']==50 and UUID(first_body['request_id']).version==4
            assert posts[0].all_headers().get('x-csrf-token')
            page.get_by_role('button',name='Saved businesses',exact=True).click()
            expect(page.locator('#query:visible,#live-discovery-query:visible')).to_have_count(1)
            page.get_by_role('button',name='Web search',exact=True).click()
            expect(prompt).to_have_value(query)
            expect(live.get_by_role('heading',name='Results for “'+query+'”',exact=True)).to_be_visible()
            assert len(posts) == 1 and len(provider_calls) == 1
            page.set_viewport_size({'width':390,'height':844})
            assert page.locator('#live-discovery-query').bounding_box()['y'] < page.locator('.discover-scope-tabs').bounding_box()['y'] < page.locator('.live-filter-chips').bounding_box()['y']
            page.screenshot(path=str(tmp_path/'live-search-mobile.png'))
            export.click()
            expect(contact).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(tmp_path/'distill-mobile-export.png'))
            export.click()
            cards=live.get_by_role('region',name='Web search results',exact=True)
            card=cards.get_by_role('button',name=name,exact=False)
            expect(card).to_be_visible()
            card.click()
            expect(live.get_by_role('heading',name=name,exact=True)).to_be_focused()
            expect(cards).not_to_be_visible()
            summary.click()
            expect(evidence.locator('blockquote')).to_be_visible()
            assert summary.bounding_box()['height'] >= 44
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(tmp_path/'source-evidence-mobile.png'))
            live.get_by_role('button',name='Back to results',exact=True).click()
            expect(card).to_be_focused()
            page.set_viewport_size({'width':1440,'height':900})
            # Live results are not silently persisted as authenticated/stored leads.
            stored = page.request.get(base + '/api/companies', params={'q': name})
            assert stored.ok and stored.json()['total'] == 0
            # Visible evidence filters never issue another request or save hidden results.
            filters=live.get_by_role('group',name='Filter results',exact=True)
            filters.get_by_role('button',name='Phone',exact=True).click()
            expect(filters.get_by_role('button',name='Phone',exact=True)).to_have_attribute('aria-pressed','true')
            expect(live.get_by_text('0 match your filters.',exact=False)).to_be_visible()
            expect(live.get_by_role('button',name='Save selected (1)',exact=True)).to_have_count(0)
            assert len(posts)==1
            filters.get_by_role('button',name='Clear filters',exact=True).click()
            expect(live.get_by_role('button',name='Save selected (1)',exact=True)).to_be_visible()
            # Only an explicit save imports the verified result. It is then available in stored lookup.
            expect(page.get_by_text('Business saved', exact=True)).to_have_count(0)
            live.get_by_role('button', name='Save selected (1)', exact=True).click()
            expect(live.get_by_text('1 lead saved to stored businesses.', exact=True)).to_be_visible(timeout=30_000)
            expect(page.get_by_text('Business saved',exact=True)).to_be_visible()
            stored = page.request.get(base + '/api/companies', params={'q': name})
            assert stored.ok and stored.json()['total'] == 1
            # Provider settings are separate; going back retains the in-memory current result.
            page.get_by_role('button', name='Workspace Settings', exact=True).click()
            page.get_by_role('button', name='Workspace Discover', exact=True).click()
            expect(live.get_by_role('heading', name='Results for “'+query+'”', exact=True)).to_be_visible()
            expect(prompt).to_have_value(query)
            expect(count).to_have_value('50')
            expect(live.get_by_text('Saved', exact=True)).to_be_visible()
            assert len(posts) == 1
            # Editing or a failed follow-up must not destroy a previous result.
            failed_query='Hiring for Software Developers'
            prompt.fill(failed_query)
            prior=live.get_by_role('status',name='Previous results',exact=True)
            expect(prior).to_contain_text('Your search query has changed.')
            expect(prior).to_contain_text('Showing the earlier search for “'+query+'”')
            expect(live.get_by_role('heading', name='Results for “'+query+'”', exact=True)).to_be_visible()
            expect(live.get_by_role('heading', name=name, exact=False)).to_be_visible()
            assert len(posts) == 1
            finish_request.clear()
            run.click()
            expect(pending).to_be_visible()
            expect(pending).to_contain_text('Searching public sources…')
            finish_request.set()
            expect(live.get_by_role('alert')).to_have_text('The provider rate limit was reached. Try again later.')
            expect(prior).to_contain_text('Search for “'+failed_query+'” did not finish.')
            expect(prior).to_contain_text('Showing the earlier search for “'+query+'”')
            expect(prior).to_contain_text('Save and export apply only to these earlier results.')
            expect(live.get_by_role('heading', name=name, exact=False)).to_be_visible()
            expect(live.get_by_role('heading', name='Results for “'+query+'”', exact=True)).to_be_visible()
            expect(live.get_by_role('link').first).to_have_attribute('href',url)
            expect(pending).to_have_count(0)
            assert len(posts) == 2 and len(provider_calls) == 2
            # Concrete provider categories survive the real runtime without leaking raw body text.
            for message in (
                'The provider rejected the API key. Update it in Settings, then try again.',
                'The selected model is unavailable. Choose another model in Settings.',
                'The provider rejected the request. Try a simpler search or choose another model in Settings.',
                'The AI provider took too long to respond. Retry the search or choose a faster model.',
            ):
                run.click()
                expect(live.get_by_role('alert')).to_have_text(message)
                expect(live.get_by_role('button',name='Open provider settings',exact=True)).to_be_visible()
                expect(live.get_by_role('heading', name='Results for “'+query+'”', exact=True)).to_be_visible()
                expect(pending).to_have_count(0)
            assert len(posts) == 6 and len(provider_calls) == 6
            # Cancellation stays cooperative: the original run is pending until its active call returns.
            finish_request.clear()
            entered_request.clear()
            run.click()
            assert entered_request.wait(10), 'Fixture provider did not begin the cancellable request'
            cancel=live.get_by_role('button',name='Cancel search',exact=True)
            expect(cancel).to_be_visible()
            cancel.click()
            expect(live.get_by_role('button',name='Cancelling…',exact=True)).to_be_disabled()
            expect(pending).to_contain_text('Stopping after the current request…')
            expect(live.get_by_role('button',name='Find leads',exact=True)).to_have_count(0)
            assert len(cancels)==1 and cancels[0].post_data_json=={'request_id':posts[-1].post_data_json['request_id']}
            finish_request.set()
            expect(live.get_by_text('Search cancelled. Previous results are still available.',exact=True)).to_be_visible()
            expect(prior).to_contain_text('Search for “'+failed_query+'” was cancelled.')
            expect(run).to_be_enabled()
            expect(live.get_by_role('heading',name='Results for “'+query+'”',exact=True)).to_be_visible()
            assert len(posts)==7
            assert 'offline-test-key' not in page.content()
            assert 'placeholder provider detail' not in page.content()
            # A business user can inspect the saved, reported location and its public source.
            live.get_by_role('button',name='Open saved business',exact=True).click()
            expect(page.locator('.profile-location')).to_have_text('Sample City')
            expect(page.get_by_role('link',name='Location source',exact=True)).to_have_attribute('href',url)

            page.goto(base+'/preview?view=discover&scenario=loading&q=fixture')
            shimmer=page.locator('.discover-skeleton .ui-shm')
            expect(shimmer.first).to_be_visible()
            expect(shimmer.first).to_have_attribute('aria-hidden','true')
            assert shimmer.first.evaluate("el=>getComputedStyle(el).animationName")=='none'
            page.goto(base+'/?view=discover')
            page.get_by_role('button', name='New research', exact=True).click()
            page.get_by_role('button', name='Recorded discovery', exact=True).click()
            page.get_by_role('button', name='Preview recording').click()
            expect(page.get_by_role('heading', name='Effective recorded plan')).to_be_visible()
            assert len(posts)==7 and len(cancels)==1 and len(provider_calls)==7
        finally:
            browser.close()
