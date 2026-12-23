"""Real application UI with injected synthetic Ollama transport; no provider network."""
import os
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
import pytest
from playwright.sync_api import expect, sync_playwright

from vsph_leads.db import ROOT, initialize

pytestmark = pytest.mark.skipif(not (ROOT / 'frontend/dist/index.html').exists(), reason='Build frontend first')


class FixtureTransport:
    evidence = 'mocked'

    def request(self, provider, method, path, *, key=None, body=None):
        assert provider == 'ollama' and key is None
        if path == '/api/tags':
            return {'models': [
                {'model': 'synthetic:local', 'size': 100, 'digest': 'a' * 64, 'details': {'format': 'gguf'}},
                {'model': 'synthetic:cloud', 'remote_host': 'https://ollama.com'},
            ]}
        if path == '/api/show':
            return {'capabilities': ['completion', 'tools'], 'model_info': {
                'general.architecture': 'synthetic', 'synthetic.context_length': 2048}}
        assert path == '/api/chat' and body is not None
        if 'tools' in body:
            return {'done': True, 'message': {'tool_calls': [
                {'function': {'name': 'check', 'arguments': {'ok': True}}}]}}
        return {'done': True, 'message': {'content': '{"ok":true}'}}


def test_settings_ui_explicit_mocked_preflight(tmp_path, monkeypatch):
    import vsph_leads.app as application
    from vsph_leads.provider_settings.service import service_for

    def factory(path):
        service = service_for(path)
        service.transport = FixtureTransport()
        return service

    db = tmp_path / 'provider-browser.db'
    initialize(db)
    monkeypatch.setattr(application, 'provider_service_for', factory)
    monkeypatch.delenv('VSPH_PROVIDER_METADATA_AUTHORIZED', raising=False)
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    base = 'http://127.0.0.1:8765'
    # No listening socket or network: use the real ASGI app, backed by its temporary DB.
    with TestClient(application.create_app(db, 8765), base_url=base) as api:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
            try:
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                external, writes, errors = [], [], []
                page.on('request', lambda r: external.append(r.url) if not r.url.startswith(base + '/') else None)
                page.on('request', lambda r: writes.append(r.url) if r.method not in ('GET', 'HEAD') else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                def dispatch(route):
                    request = route.request
                    if not request.url.startswith(base + '/'):
                        return route.abort()
                    url = urlsplit(request.url)
                    path = url.path + ('?' + url.query if url.query else '')
                    headers = {k: v for k, v in request.all_headers().items()
                               if k in ('content-type', 'origin', 'sec-fetch-site', 'x-csrf-token')}
                    response = api.request(request.method, path, headers=headers, content=request.post_data_buffer)
                    return route.fulfill(status=response.status_code, body=response.content,
                                         content_type=response.headers.get('content-type', 'application/octet-stream'))

                page.route('**/*', dispatch)
                page.on('dialog', lambda dialog: dialog.accept())
                page.goto(base+'/?view=discover')
                expect(page.get_by_role('button', name='Provider settings', exact=True)).to_have_count(0)
                # Searching stored records is model-free, including after a provider is configured.
                expect(page.get_by_role('button', name='Model', exact=True)).to_have_count(0)
                expect(page.get_by_role('button', name='Find leads', exact=True)).to_be_visible()
                page.get_by_role('button', name='Open workspace menu').click()
                page.get_by_role('button', name='Workspace Settings').click()
                panel = page.get_by_role('region', name='AI connection')
                expect(panel.get_by_text('Choose a provider and save your API key.', exact=True)).to_be_visible()
                expect(panel.get_by_label('Credential source')).to_have_count(0)
                expect(panel.get_by_label('API key', exact=True)).to_be_visible()
                assert not writes
                panel.get_by_label('Provider', exact=True).select_option('ollama')
                panel.get_by_role('button', name='Connect Ollama').click()
                expect(panel.get_by_text('Choose a model to start research.', exact=True)).to_be_visible()
                assert len(writes) == 1
                panel.get_by_role('button', name='Discover models').click()
                model = panel.get_by_label('Discovered model')
                expect(model.locator('option', has_text='synthetic:local')).to_have_count(1,timeout=20000)
                expect(model.locator('option', has_text='synthetic:cloud')).to_have_count(0)
                model.select_option('synthetic:local')
                panel.get_by_role('button', name='Save model').click()
                expect(panel.get_by_role('button',name='Edit connection')).to_be_visible()
                expect(model).to_have_count(0)
                preflight = panel.get_by_role('button', name='Test connection')
                expect(preflight).to_be_enabled()
                preflight.click()
                expect(panel.get_by_text('Connection test passed.', exact=True)).to_be_visible()
                panel.get_by_role('button',name='Edit connection').click()
                panel.get_by_text('Advanced', exact=True).click()
                expect(panel.get_by_text('supported · tested · mocked', exact=True)).to_be_visible()
                expect(panel.get_by_role('term').filter(has_text='Tool calling')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(tmp_path / 'provider-settings-narrow.png'), full_page=True)
                page.set_viewport_size({'width': 1440, 'height': 900})
                page.screenshot(path=str(tmp_path / 'provider-settings-desktop.png'), full_page=True)
                page.reload()
                expect(panel.locator('.provider-summary')).to_contain_text('synthetic:local')
                expect(panel.get_by_label('Discovered model')).to_have_count(0)
                expect(panel.get_by_text('Connection test passed.', exact=True)).to_be_visible()
                assert not external and not errors
                assert len(writes) == 4
                assert all(url.startswith(base + '/api/provider-settings') for url in writes)
                page.get_by_role('button', name='Workspace Discover').click()
                expect(page.get_by_role('button', name='Model', exact=True)).to_have_count(0)
                expect(page.get_by_role('button', name='Find leads', exact=True)).to_be_visible()
                expect(page.get_by_role('button', name='Save default')).to_have_count(0)
                assert len(writes) == 4
            finally:
                browser.close()


def test_switch_saved_providers_without_repasting(tmp_path, monkeypatch):
    """Two independently saved configurations, switching and key expiry through the real UI/API."""
    from contextlib import ExitStack
    import vsph_leads.app as application

    db=tmp_path/'saved-providers.db'
    initialize(db)
    for env in ('GROQ_API_KEY','GEMINI_API_KEY','GOOGLE_API_KEY'):
        monkeypatch.delenv(env,raising=False)
    base='http://127.0.0.1:8765'
    keys=('fixture-groq-key-for-ui-only','fixture-gemini-key-for-ui-only')
    with ExitStack() as stack, sync_playwright() as p:
        app=application.create_app(db,8765)
        api=stack.enter_context(TestClient(app,base_url=base))
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
        try:
            page=browser.new_page(viewport={'width':390,'height':844})
            external=[]; writes=[]; errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def dispatch(route):
                req=route.request
                if not req.url.startswith(base+'/'):
                    external.append(req.url);route.abort();return
                url=urlsplit(req.url)
                path=url.path+('?' + url.query if url.query else '')
                if req.method not in ('GET','HEAD'):
                    writes.append(path)
                headers={k:v for k,v in req.all_headers().items() if k in ('content-type','origin','sec-fetch-site','x-csrf-token')}
                response=api.request(req.method,path,headers=headers,content=req.post_data_buffer)
                route.fulfill(status=response.status_code,body=response.content,content_type=response.headers.get('content-type','application/octet-stream'))
            page.route('**/*',dispatch)
            page.goto(base+'/?view=settings')
            panel=page.get_by_role('region',name='AI connection')
            provider=panel.get_by_label('Provider',exact=True)
            secret=panel.get_by_label('API key',exact=True)
            model=panel.get_by_label('Model ID',exact=True)
            remember=panel.get_by_role('checkbox',name='Remember key on this device')
            def ensure_editor():
                edit=panel.get_by_role('button',name='Edit connection',exact=True)
                if edit.is_visible(): edit.click()
            def check_active(provider_id,model_id):
                # Wait for the asynchronous settings mutation before reading persistence.
                expect(panel).to_have_attribute('aria-busy','false',timeout=20000)
                active=api.get('/api/provider-settings').json()
                assert active['provider']==provider_id and active['selected_model']==model_id
            def save(provider_id,key,model_id):
                ensure_editor()
                provider.select_option(provider_id)
                if remember.count(): remember.uncheck()
                secret.fill(key)
                panel.get_by_role('button',name='Save API key',exact=True).click()
                expect(panel.get_by_text('API key saved.',exact=True)).to_be_visible()
                model.fill(model_id)
                panel.get_by_role('button',name='Save model',exact=True).click()
                expect(panel.get_by_text('Connection not tested.',exact=True)).to_be_visible()
            save('groq',keys[0],'groq-fixture-model')
            expect(panel.get_by_role('button',name='Edit connection')).to_be_visible()
            expect(model).to_have_count(0)
            ensure_editor()
            panel.get_by_text('Advanced',exact=True).click()
            mode=panel.get_by_label('Tool calling')
            mode.select_option('json')
            panel.get_by_role('button',name='Save tool calling').click()
            expect(panel.get_by_role('button',name='Save tool calling')).to_be_disabled()
            save('gemini',keys[1],'gemini-fixture-model')
            expect(panel.get_by_role('button',name='Edit connection')).to_be_visible()
            expect(provider).to_have_count(0)
            expect(model).to_have_count(0)
            expect(panel.locator('.provider-summary')).to_contain_text('gemini-fixture-model')
            for _ in range(4):
                dismiss=page.locator('.app-toast-dismiss').first
                if not dismiss.is_visible(): break
                dismiss.click()
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(tmp_path/'settings-summary-mobile.png'),full_page=True)
            for width in (1440,1900):
                page.set_viewport_size({'width':width,'height':1436 if width==1900 else 900})
                assert page.locator('.operations-page').bounding_box()['width']<=1041
                page.screenshot(path=str(tmp_path/f'settings-summary-{width}.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            ensure_editor()
            expect(provider).to_be_focused()
            expect(panel.get_by_role('heading',name='Provider and key')).to_be_visible()
            panel.get_by_text('Manage connection',exact=True).click()
            expect(panel.get_by_role('heading',name='Research model')).to_be_visible()
            key_actions=panel.locator('.provider-key-actions')
            model_actions=panel.locator('.provider-model-actions')
            expect(key_actions.get_by_role('button',name='Replace API key')).to_be_visible()
            expect(key_actions.get_by_role('button',name='Remove key')).to_be_visible()
            expect(model_actions.get_by_role('button',name='Save model')).to_be_visible()
            expect(model_actions.get_by_role('button',name='Test connection')).to_be_visible()
            assert key_actions.get_by_role('button',name='Replace API key').bounding_box()['height']>=44
            for group in (key_actions,model_actions):
                boxes=[button.bounding_box() for button in group.get_by_role('button').all()]
                assert len(boxes)==2 and abs(boxes[0]['height']-boxes[1]['height'])<=1 and min(b['height'] for b in boxes)>=44
            expect(panel.get_by_text('Optional. Tests the saved model with one small request.',exact=True)).to_be_visible()
            # Capture the settled form rather than temporary confirmation overlays.
            for _ in range(4):
                dismiss=page.locator('.app-toast-dismiss').first
                if not dismiss.is_visible(): break
                dismiss.click()
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(tmp_path/'provider-shared-mobile.png'),full_page=True)
            page.set_viewport_size({'width':1280,'height':840})
            assert panel.locator('.provider-ledger .provider-panel form').first.bounding_box()['width']<=541
            assert panel.locator('.provider-ledger .provider-panel form').nth(1).bounding_box()['width']<=541
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=str(tmp_path/'provider-shared-desktop.png'),full_page=True)
            page.set_viewport_size({'width':768,'height':840})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.set_viewport_size({'width':390,'height':844})
            expect(provider.locator('option[value=groq]')).to_have_text('Groq · Saved')
            expect(provider.locator('option[value=gemini]')).to_have_text('Google Gemini · Active')
            provider.select_option('groq')
            expect(panel.locator('.provider-current')).to_have_text('Active provider: Google Gemini · gemini-fixture-model')
            expect(panel.locator('.saved-provider')).to_contain_text('groq-fixture-model · JSON actions')
            expect(secret).to_have_count(0)
            panel.get_by_text('Manage connection',exact=True).click()
            panel.get_by_role('button',name='Replace API key').click()
            expect(secret).to_have_value('')
            expect(secret).to_be_focused()
            panel.get_by_role('button',name='Cancel',exact=True).click()
            expect(secret).to_have_count(0)
            expect(panel.get_by_role('button',name='Replace API key')).to_be_focused()
            before=len(writes)
            panel.get_by_role('button',name='Use saved provider',exact=True).click()
            expect(provider).to_have_value('groq')
            check_active('groq','groq-fixture-model')
            expect(model).to_have_value('groq-fixture-model')
            expect(mode).to_have_value('json')
            assert writes[before:]==['/api/provider-settings/activate']
            page.reload()
            expect(panel.locator('.provider-summary')).to_contain_text('groq-fixture-model')
            expect(model).to_have_count(0)
            ensure_editor()
            expect(model).to_have_value('groq-fixture-model')
            provider.select_option('gemini')
            before=len(writes)
            panel.get_by_role('button',name='Use saved provider',exact=True).click()
            expect(provider).to_have_value('gemini')
            check_active('gemini','gemini-fixture-model')
            expect(model).to_have_value('gemini-fixture-model')
            assert writes[before:]==['/api/provider-settings/activate']
            # OpenRouter catalog is requested explicitly; exact alias and manual fallback both work.
            class CatalogFixture:
                evidence='mocked'
                def request(self,provider_name,method,path,*,key=None,body=None):
                    assert (provider_name,method,path)==('openrouter','GET','/api/v1/models')
                    assert key=='fixture-openrouter-key-for-ui-only' and body is None
                    return {'data':[{'id':'~openrouter/alpha'},{'id':'vendor/beta'},{'id':'vendor/gamma'}]}
            original_transport=app.state.provider_settings.transport
            app.state.provider_settings.transport=CatalogFixture()
            provider.select_option('openrouter')
            if remember.count(): remember.uncheck()
            secret.fill('fixture-openrouter-key-for-ui-only')
            panel.get_by_role('button',name='Save API key',exact=True).click()
            expect(panel.get_by_text('API key saved.',exact=True)).to_be_visible()
            expect(secret).to_have_count(0)
            before=len(writes)
            panel.get_by_role('button',name='Discover models',exact=True).click()
            search=panel.get_by_label('Search models')
            picker=panel.get_by_label('Model',exact=True)
            expect(search).to_be_visible()
            assert writes[before:]==['/api/provider-settings/discover']
            search.fill('alpha')
            search.press('Enter')
            expect(picker.locator('option',has_text='~openrouter/alpha')).to_have_count(1)
            expect(picker.locator('option',has_text='vendor/beta')).to_have_count(0)
            assert writes[before:]==['/api/provider-settings/discover']
            search.press('Tab')
            expect(picker).to_be_focused()
            picker.press('ArrowDown')
            expect(picker).to_have_value('~openrouter/alpha')
            panel.get_by_role('button',name='Save model',exact=True).click()
            expect(panel.locator('.provider-summary')).to_contain_text('~openrouter/alpha')
            ensure_editor()
            expect(picker).to_have_value('~openrouter/alpha')
            check_active('openrouter','~openrouter/alpha')
            panel.get_by_role('button',name='Enter model ID manually').click()
            expect(model).to_be_focused()
            model.fill('openrouter/alpha')
            panel.get_by_role('button',name='~openrouter/alpha',exact=True).click()
            expect(picker).to_have_value('~openrouter/alpha')
            panel.get_by_role('button',name='Enter model ID manually').click()
            model.fill('vendor/unlisted')
            panel.get_by_role('button',name='Save model',exact=True).click()
            check_active('openrouter','vendor/unlisted')
            # Catalog failure must leave the manual option usable, not report connection readiness.
            from vsph_leads.provider_settings.adapters import ProviderFailure
            def fail_catalog(*args,**kwargs): raise ProviderFailure('service_unavailable')
            monkeypatch.setattr(app.state.provider_settings.transport,'request',fail_catalog)
            panel.get_by_role('button',name='Discover models',exact=True).click()
            expect(panel.get_by_role('alert')).to_contain_text('The provider is temporarily unavailable.')
            expect(model).to_be_enabled()
            expect(model).to_have_value('vendor/unlisted')
            model.fill('~invalid')
            panel.get_by_role('button',name='Save model',exact=True).click()
            expect(panel.get_by_text('Enter the exact model ID from the provider’s catalog.',exact=True)).to_be_visible()
            check_active('openrouter','vendor/unlisted')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            app.state.provider_settings.transport=original_transport
            provider.select_option('gemini')
            panel.get_by_role('button',name='Use saved provider',exact=True).click()
            expect(model).to_have_value('gemini-fixture-model')
            check_active('gemini','gemini-fixture-model')
            # An explicit connection test can fail without failing local setup or exposing raw provider details.
            from vsph_leads.provider_settings.adapters import ProviderFailure
            def reject_probe(_settings): raise ProviderFailure('model_not_found')
            monkeypatch.setattr(app.state.provider_settings,'_runtime_probe',reject_probe)
            panel.get_by_role('button',name='Test connection',exact=True).click()
            expect(panel.get_by_role('alert')).to_have_text('Connection test failed. The provider could not find this model. Check the model ID or discover available models.')
            expect(panel.get_by_text('model_not_found',exact=True)).to_have_count(0)
            expect(panel.get_by_role('status')).to_have_count(0)
            expect(panel.get_by_text('Connection test passed.',exact=True)).to_have_count(0)
            # New application service for the same workspace retains non-secret profiles only.
            api=stack.enter_context(TestClient(application.create_app(db,8765),base_url=base))
            page.reload()
            expect(panel.get_by_text('Session key is not available. Paste it again to use this provider.',exact=True)).to_be_visible()
            expect(model).to_have_value('gemini-fixture-model')
            expect(model).to_be_disabled()
            provider.select_option('groq')
            expect(provider.locator('option[value=groq]')).to_have_text('Groq · Key required')
            panel.get_by_role('button',name='Use saved provider',exact=True).click()
            expect(provider).to_have_value('groq')
            check_active('groq','groq-fixture-model')
            expect(model).to_have_value('groq-fixture-model')
            expect(model).to_be_disabled()
            body=page.locator('body').inner_text()
            status=api.get('/api/provider-settings').text
            storage=page.evaluate('JSON.stringify([localStorage,sessionStorage])')
            assert all(k not in body+status+storage for k in (*keys,'fixture-openrouter-key-for-ui-only'))
            assert not external and not errors
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        finally:
            browser.close()
