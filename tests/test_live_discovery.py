"""The local Discover live action uses the real runtime boundary, never a live network."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from vsph_leads.agent_runtime import flow, providers
from vsph_leads.agent_runtime.contracts import Evidence
from vsph_leads.agent_runtime.flow import FlowResult, Lead
from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'
ROUTE = '/api/discovery/live'
SOURCE = 'https://example.test/contact'
QUERY = {'query': 'dental clinics in Mumbai'}
SECRET = 'fixture-secret-not-for-client'
SETUP = {
    'VSPH_LIVE_DISCOVERY_LOCAL_ENABLED': '1',
    'VSPH_LIVE_DISCOVERY_EGRESS_ISOLATED': '1',
    'VSPH_GROQ_FREE_PLAN_CONFIRMED': '1',
    'GROQ_API_KEY': SECRET,
}


@pytest.fixture(scope='module')
def app(tmp_path_factory):
    # These live result checks never write stored records. Migrate once.
    db = tmp_path_factory.mktemp('live-discovery') / 'discovery.sqlite3'
    initialize(db)
    return create_app(db)


@pytest.fixture(autouse=True)
def configured_workspace(monkeypatch):
    for key, value in SETUP.items():
        monkeypatch.setenv(key, value)


def client(app, peer='127.0.0.1'):
    return TestClient(app, base_url=BASE, client=(peer, 54321))


def headers(c):
    return {'Origin': BASE, 'X-CSRF-Token': c.get('/api/session').json()['csrf_token']}


@pytest.fixture
def hardik(monkeypatch):
    """Stop at live adapter boundaries; no real key, provider, SearXNG or Chromium."""
    provider = SimpleNamespace(model='openai/gpt-oss-20b', max_tokens=2048)
    build = Mock(return_value=provider)
    run = Mock(return_value=FlowResult(
        status='completed', provider='groq', model=provider.model, steps=2, tool_calls=1,
        leads=[Lead(name='Example Dental', source_url=SOURCE, phone=None, location='Example Borough', notes=SECRET,
                    field_evidence={'name': ['e1'], 'source_url': ['e1'], 'location':['e1']})],
        evidence=[Evidence(id='e1', tool='fetch_page', source_url=SOURCE, excerpt=SECRET,
                           payload={'internal': SECRET}, observed_at=datetime.now(timezone.utc))],
        events=[{'detail': SECRET}],
    ))
    monkeypatch.setattr(providers, 'build_provider', build)
    monkeypatch.setattr(flow, 'run_discovery', run)
    return build, run


@pytest.mark.parametrize('key', ['GROQ_API_KEY'])
def test_required_settings_fail_closed_individually(app, hardik, monkeypatch, key):
    monkeypatch.setenv(key, '')
    with client(app) as c:
        assert c.get(ROUTE).json()['enabled'] is False
        r = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert r.status_code == 503
    assert SECRET not in r.text
    hardik[0].assert_not_called()
    hardik[1].assert_not_called()


def test_nonlocal_peer_cannot_start_research(app, hardik):
    with client(app, '192.0.2.10') as c:
        r = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert r.status_code in (403, 503)
    hardik[0].assert_not_called()
    hardik[1].assert_not_called()


def test_csrf_still_required(app, hardik):
    with client(app) as c:
        r = c.post(ROUTE, headers={'Origin': BASE}, json=QUERY)
    assert r.status_code == 403
    assert r.json()['error']['code'] == 'csrf_required'
    hardik[0].assert_not_called()
    hardik[1].assert_not_called()


@pytest.mark.parametrize('body', [
    {'query': 'x'}, {'query': 'x' * 241},
    {**QUERY, 'provider': 'openrouter'}, {**QUERY, 'api_key': 'from-browser'},
    *({**QUERY,'limit':v} for v in (0,51,True,2.5,'25',None)),
])
def test_only_valid_query_is_accepted(app, hardik, body):
    with client(app) as c:
        r = c.post(ROUTE, headers=headers(c), json=body)
    assert r.status_code == 422
    hardik[0].assert_not_called()
    hardik[1].assert_not_called()


def test_returns_curated_runtime_lead_without_raw_trace(app, hardik):
    with client(app) as c:
        readiness = c.get(ROUTE)
        assert readiness.json()['enabled'] is True
        assert SECRET not in readiness.text
        r = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert r.status_code == 200
    data = r.json()
    assert data['status'] == 'completed'
    assert data.get('reason') is None
    assert len(data['leads']) == 1
    lead = data['leads'][0]
    assert (lead['name'], lead['source_url']) == ('Example Dental', SOURCE)
    assert lead.get('phone') is None
    assert lead['field_sources']['name'] == [SOURCE]
    assert SECRET not in r.text
    assert 'events' not in data
    build, run = hardik
    build.assert_called_once()
    run.assert_called_once()
    assert build.call_args.args[0] == 'groq'
    assert build.call_args.kwargs.get('mode', 'native') == 'native'
    assert run.call_args.args[0] == QUERY['query']
    assert run.call_args.args[1] is build.return_value


def test_research_summary_reports_actual_proposed_and_omitted_counts(app, hardik):
    build, run = hardik
    result = run.return_value
    result.proposed_count = 4
    result.rejected_leads = 1
    result.events = [{'type':'TOOL_COMPLETED','tool':'search_public','status':'ok'},
                     {'type':'TOOL_COMPLETED','tool':'search_public','status':'ok'},
                     {'type':'TOOL_COMPLETED','tool':'fetch_page','status':'ok'},
                     {'private':SECRET}]
    # A second runtime lead has an unsafe source. It is not exposed by the
    # final public-link boundary; one remaining model row was a duplicate.
    result.leads.append(Lead(name='Unsafe source', source_url='http://127.0.0.1/'))
    with client(app) as c:
        r = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert r.status_code == 200
    summary = r.json()
    assert {key:summary[key] for key in ('proposed_count','verified_count','rejected_count','search_calls','stop_reason')} == {
        'proposed_count':4,'verified_count':1,'rejected_count':2,'search_calls':2,'stop_reason':'model_finished'}
    assert SECRET not in r.text
    assert 'events' not in summary


@pytest.mark.parametrize(('reason', 'expected'), [
    ('provider_error: HTTP 429: ' + SECRET, 'provider_rate_limited'),
    ('provider_error: HTTP 401: ' + SECRET, 'provider_auth_failed'),
    ('provider_error: HTTP 403: ' + SECRET, 'provider_permission_denied'),
    ('provider_error: HTTP 404: ' + SECRET, 'provider_model_not_found'),
    ('provider_error: HTTP 400: ' + SECRET, 'provider_request_invalid'),
    ('provider_error: HTTP 503: ' + SECRET, 'provider_unavailable'),
    ('provider_error: TimeoutError', 'provider_timeout'),
    ('provider_error: provider connection error', 'provider_connection_failed'),
    ('provider_error: malformed provider response', 'provider_response_invalid'),
    ('provider_error: ' + SECRET, 'provider_error'),
    ('provider_auth_failed', 'provider_auth_failed'),
    ('step_budget', 'step_budget'),
    ('tool_budget', 'tool_budget'),
    ('no_progress', 'no_progress'),
    ('invalid_final', 'invalid_final'),
    ('search_unavailable', 'search_unavailable'),
])
def test_failed_run_is_visible_sanitized_and_not_retried(app, hardik, reason, expected):
    build, run = hardik
    run.return_value = FlowResult(status='failed', reason=reason, provider='groq', model='test')
    with client(app) as c:
        r = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert r.status_code == 200
    assert r.json()['status'] == 'failed'
    assert r.json()['reason'] == expected
    assert r.json()['leads'] == []
    assert SECRET not in r.text
    build.assert_called_once()
    run.assert_called_once()

def test_proxy_forwarded_request_cannot_activate_local_runtime(app, hardik):
    with client(app) as c:
        proxy_headers = {'Forwarded': 'for=192.0.2.10'}
        assert c.get(ROUTE, headers=proxy_headers).json()['enabled'] is False
        r = c.post(ROUTE, headers={**headers(c), **proxy_headers}, json=QUERY)
    assert r.status_code in (403, 503)
    hardik[0].assert_not_called()
    hardik[1].assert_not_called()


def test_runtime_exception_is_sanitized_and_slot_is_released(app, hardik):
    build, run = hardik
    run.side_effect = [OSError('fixture failure ' + SECRET), run.return_value]
    with client(app) as c:
        signed = headers(c)
        first = c.post(ROUTE, headers=signed, json=QUERY)
        assert first.status_code == 502
        assert first.json()['error']['code'] == 'live_search_failed'
        assert SECRET not in first.text
        assert run.call_count == build.call_count == 1
        second = c.post(ROUTE, headers=signed, json=QUERY)
    assert second.status_code == 200
    assert second.json()['status'] == 'completed'
    assert run.call_count == build.call_count == 2


def test_unsupported_link_drops_only_what_cannot_be_shown(app, hardik):
    _, run = hardik
    run.return_value.leads = [
        Lead(name='No web source', source_url='ftp://example.test/record'),
        Lead(name='Valid source', source_url=SOURCE, website='ftp://example.test/home',
             field_evidence={'name': ['e1'], 'source_url': ['e1']}),
    ]
    with client(app) as c:
        response = c.post(ROUTE, headers=headers(c), json=QUERY)
    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'completed'
    assert [lead['name'] for lead in body['leads']] == ['Valid source']
    assert body['leads'][0]['source_url'] == SOURCE
    assert body['leads'][0]['website'] is None

def test_local_setup_needs_no_admin_attestation(app, hardik, monkeypatch):
    for key in SETUP:
        if key != 'GROQ_API_KEY':
            monkeypatch.setenv(key, '')
    with client(app) as c:
        assert c.get(ROUTE).json()['enabled'] is True
        assert c.post(ROUTE, headers=headers(c), json=QUERY).json()['status'] == 'completed'


def test_explicit_save_is_idempotent_and_rejects_unowned_ids(app, hardik):
    with client(app) as c:
        signed = headers(c)
        result = c.post(ROUTE, headers=signed, json=QUERY).json()
        data = {'run_id': result['run_id'], 'lead_ids': [result['leads'][0]['lead_id']]}
        assert c.post(ROUTE+'/save', headers=signed, json={**data, 'lead_ids': ['forged']}).status_code == 422
        assert c.post(ROUTE+'/save', headers=signed, json={**data, 'run_id':'other'}).status_code == 404
        assert c.post(ROUTE+'/save', headers=signed, json={**data, 'lead': {'name':'Forged'}}).status_code == 422
        assert c.post(ROUTE+'/save', json=data).status_code == 403
        result = c.post(ROUTE+'/save', headers=signed, json=data)
        assert result.status_code == 200
        ids = result.json()
        assert ids['saved'] == 1
        assert c.post(ROUTE+'/save', headers=signed, json=data).json() == ids
        detail = c.get('/api/companies/'+ids['company_ids'][0]).json()
        assert detail['business_name'] == 'Example Dental'
        observations = detail['source_details']['observations']
        assert len(observations) == 1
        assert observations[0]['source_id'] == 'live_public_web_v1'
        assert observations[0]['source_url'] == SOURCE
        assert observations[0]['live_details']['field_sources']['name'] == [SOURCE]
        stored = c.get('/api/companies', params={'q':'Example Borough'}).json()
        assert stored['total'] == 1
        assert stored['items'][0]['id'] == ids['company_ids'][0]
        summary = c.get('/api/search', params={'q':'Example Borough'}).json()
        assert summary['total'] == 1
        assert summary['items'][0]['latest_live_details']['location'] == 'Example Borough'
        assert summary['items'][0]['latest_live_source_url'] == SOURCE
        assert SECRET not in str(detail)


def test_selected_session_key_and_model_used_without_groq_fallback(tmp_path, hardik, monkeypatch):
    db = tmp_path / 'byok.sqlite3'
    initialize(db)
    with client(create_app(db)) as c:
        signed = headers(c)
        settings = '/api/provider-settings'
        payload = {'provider':'gemini','credential_source':'session','tool_mode':'json'}
        assert c.put(settings, headers=signed, json=payload).status_code == 200
        assert c.get(ROUTE).json()['enabled'] is False
        assert c.put(settings+'/credential', headers=signed, json={'key':SECRET}).status_code == 200
        assert c.put(settings+'/model', headers=signed, json={'model_id':'gemini-fixture'}).status_code == 200
        cap = c.get(ROUTE)
        assert cap.json() == {'enabled':True,'provider':'gemini','model':'gemini-fixture','reason':None}
        assert SECRET not in cap.text
        resp = c.post(ROUTE, headers=signed, json=QUERY)
        assert resp.status_code == 200
        call = hardik[0].call_args
        assert call.args[0] == 'gemini'
        assert call.args[1]['GEMINI_API_KEY'] == SECRET
        assert 'GROQ_API_KEY' not in call.args[1]
        assert call.kwargs == {'model':'gemini-fixture','mode':'json'}
        assert SECRET not in resp.text
        assert c.post(settings+'/credential/remove', headers=signed, json={'confirmed':True}).status_code == 200
        assert c.get(ROUTE).json()['reason'] == 'credential_unavailable'

def test_invalid_browser_numeric_aliases_are_not_links():
    from vsph_leads.agent_runtime.live import _browser_link
    for url in ('http://127.1/', 'http://0x7f.1/', 'http://%31%32%37.0.0.1/','http://example.test:8765/'):
        assert _browser_link(url) is None


def test_live_default_count_honest_partial_and_larger_output_budget(app, hardik):
    with client(app) as c:
        result = c.post(ROUTE, headers=headers(c), json=QUERY).json()
    assert result['requested_count']==25 and result['returned_count']==1
    assert hardik[1].call_args.kwargs['limit']==25
    assert hardik[0].return_value.max_tokens==8192
    hardik[1].assert_called_once()


def test_live_accepts_smaller_request_and_retains_fifty_verified_results(tmp_path, hardik):
    db = tmp_path / 'large.sqlite3'
    initialize(db)
    rows = [Lead(name=f'Fixture Clinic {i:02d}', source_url=f'https://fixture-{i}.test/',
                 field_evidence={'name':[str(i)],'source_url':[str(i)]}) for i in range(50)]
    evidence = [Evidence(id=str(i),tool='search_public',source_url=row.source_url,
                         observed_at=datetime.now(timezone.utc),excerpt=row.name) for i,row in enumerate(rows)]
    hardik[1].return_value = FlowResult(status='completed',provider='groq',model='fixture-model',leads=rows,evidence=evidence)
    with client(create_app(db)) as c:
        signed = headers(c)
        small = c.post(ROUTE,headers=signed,json={**QUERY,'limit':3}).json()
        assert small['requested_count']==3 and small['returned_count']==3 and len(small['leads'])==3
        result = c.post(ROUTE,headers=signed,json={**QUERY,'limit':50}).json()
        assert result['requested_count']==50 and result['returned_count']==50 and len(result['leads'])==50
        assert hardik[1].call_args.kwargs['limit']==50
        selected={'run_id':result['run_id'],'lead_ids':[r['lead_id'] for r in result['leads']]}
        saved=c.post(ROUTE+'/save',headers=signed,json=selected)
        assert saved.is_success and saved.json()['saved']==50
        assert c.get('/api/companies').json()['total']==50
        assert c.post(ROUTE+'/save',headers=signed,json=selected).json()['saved']==50
        assert c.get('/api/companies').json()['total']==50
        too_many={**selected,'lead_ids':selected['lead_ids']+['unowned']}
        assert c.post(ROUTE+'/save',headers=signed,json=too_many).status_code==422
    assert hardik[0].call_count==hardik[1].call_count==2


def test_cancel_before_registration_is_scoped_and_skips_provider(app, hardik):
    from uuid import uuid4
    request_id = str(uuid4())
    with client(app) as c:
        signed = headers(c)
        assert c.post(ROUTE+'/cancel',json={'request_id':request_id}).status_code==403
        assert c.post(ROUTE+'/cancel',headers=signed,json={'request_id':'bad-id'}).status_code==422
        assert c.post(ROUTE,headers=signed,json={**QUERY,'request_id':'bad-id'}).status_code==422
        response = c.post(ROUTE+'/cancel',headers=signed,json={'request_id':request_id})
        assert response.json()=={'status':'cancel_requested','request_id':request_id}
        cancelled = c.post(ROUTE,headers=signed,json={**QUERY,'request_id':request_id})
        assert cancelled.json()=={'status':'cancelled','reason':'cancelled','leads':[]}
        assert c.post(ROUTE+'/cancel',headers=signed,json={'request_id':request_id}).json()['status']=='finished'
        assert c.post(ROUTE,headers=signed,json={**QUERY,'request_id':request_id}).status_code==409
        assert not hardik[0].called and not hardik[1].called
        # A different request is not cancelled.
        fresh=c.post(ROUTE,headers=signed,json={**QUERY,'request_id':str(uuid4())})
        assert fresh.json()['status']=='completed'


def test_cancel_delayed_provider_no_new_work_no_new_cache_and_previous_result_survives(tmp_path,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from uuid import uuid4
    from vsph_leads.agent_runtime.contracts import ActionProposal, ModelResponse
    from vsph_leads.agent_runtime import providers
    db=tmp_path/'cancel.sqlite3';initialize(db)
    entered,released=Event(),Event()
    provider_calls=[]
    search_calls=[]

    class FixtureProvider:
        model='fixture-model'
        def __init__(self, kind):
            self.kind=kind
            self.steps=0
        def complete(self, request):
            provider_calls.append(self.kind)
            self.steps+=1
            if self.kind=='delay':
                entered.set()
                assert released.wait(10)
                return ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':QUERY['query']})])
            if self.kind=='first' and self.steps==1:
                return ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':QUERY['query']})])
            final={'leads':[{'name':'Example Dental','source_url':SOURCE}]} if self.kind=='first' else {'leads':[]}
            return ModelResponse(final=final)

    build=Mock(side_effect=[FixtureProvider('first'),FixtureProvider('delay'),FixtureProvider('fresh')])
    monkeypatch.setattr(providers,'build_provider',build)
    def offline_search(self,query,limit=15,page=1):
        search_calls.append(query)
        return [{'rank':1,'title':'Example Dental','url':SOURCE,'snippet':'Example Dental in Mumbai'}]
    monkeypatch.setattr('vsph_leads.agent_runtime.search.SearxngSearch.search',offline_search)
    app_instance=create_app(db)
    with client(app_instance) as c, ThreadPoolExecutor(max_workers=1) as executor:
        signed=headers(c)
        first_id=str(uuid4())
        previous=c.post(ROUTE,headers=signed,json={**QUERY,'request_id':first_id}).json()
        assert previous['status']=='completed' and len(previous['leads'])==1
        assert c.post(ROUTE+'/cancel',headers=signed,json={'request_id':first_id}).json()['status']=='finished'
        active_id=str(uuid4())
        future=executor.submit(c.post,ROUTE,headers=signed,json={**QUERY,'request_id':active_id})
        try:
            assert entered.wait(10)
            # An unrelated request ID does not cancel the running provider.
            other=c.post(ROUTE+'/cancel',headers=signed,json={'request_id':str(uuid4())})
            assert other.json()['status']=='cancel_requested'
            assert c.post(ROUTE+'/cancel',headers=signed,json={'request_id':active_id}).json()['status']=='cancel_requested'
            assert not future.done()
        finally:
            released.set()
        result=future.result(timeout=10)
        assert result.json()=={'status':'cancelled','reason':'cancelled','leads':[]}
        assert provider_calls==['first','first','delay'] and search_calls==[QUERY['query']]
        assert list(app_instance.state.live_results)==[previous['run_id']]
        selected={'run_id':previous['run_id'],'lead_ids':[previous['leads'][0]['lead_id']]}
        assert c.post(ROUTE+'/save',headers=signed,json=selected).json()['saved']==1
        fresh=c.post(ROUTE,headers=signed,json={**QUERY,'request_id':str(uuid4())})
        assert fresh.json()['status']=='completed'
        assert provider_calls[-1]=='fresh'


def test_live_evidence_only_displays_attributed_safe_actual_text(app, hardik):
    """A mocked flow returns real verifier IDs; only attributable excerpts leave the API."""
    from vsph_leads.agent_runtime.verify import verify_leads

    _, run = hardik
    date = datetime(2026, 12, 20, 10, 45, tzinfo=timezone.utc)
    contact = 'https://example.test/contact'
    token_url = 'https://example.test/office?access_token=not-for-client'
    unrelated = 'https://unrelated.example.test/'
    records = [
        Evidence(id='identity',tool='search_public',source_url=SOURCE,
                 excerpt='<b>Example Dental</b> in Example Borough. <script>secret script</script> Public.',
                 payload={'title':'Example Dental','internal':SECRET},observed_at=date),
        Evidence(id='detail',tool='extract_page',source_url=contact,
                 excerpt=' '.join(['Public information']*30)+' Phone +91 98765 43210. '+SECRET+' API key: nonsense-private',
                 payload={'title':'Example Dental','artifact_id':SECRET},observed_at=date),
        Evidence(id='same-url-unrelated',tool='search_public',source_url=SOURCE,
                 excerpt='Not this company. Other Practice in West Town. Other private observation.',
                 observed_at=date),
        Evidence(id='different-url',tool='search_public',source_url=unrelated,
                 excerpt='Example Dental has unrelated evidence that should not leak.',observed_at=date),
        Evidence(id='token-url',tool='extract_page',source_url=token_url,
                 excerpt='Example Dental 123 staff',observed_at=date),
        Evidence(id='receipt',tool='fetch_page',source_url=SOURCE,excerpt='Retrieved public page (HTTP 200)',observed_at=date),
    ]
    leads,_=verify_leads({'leads':[{'name':'Example Dental','source_url':SOURCE,'website':'https://example.test/',
                                  'location':'Example Borough','phone':'+91 98765 43210','size':'123 staff'}]}, records)
    assert len(leads)==1 and leads[0].size=='123 staff'
    run.return_value=FlowResult(status='completed',provider='groq',model='test',leads=leads,evidence=records)
    with client(app) as c:
        r=c.post(ROUTE,headers=headers(c),json=QUERY)
        assert r.status_code==200
        lead=r.json()['leads'][0]
        excerpts=lead['evidence']
        assert len(excerpts)<=12 and all(0<len(e['excerpt'])<=360 for e in excerpts)
        assert any(e['kind']=='search_snippet' and 'name' in e['fields'] and 'Example Dental' in e['excerpt'] for e in excerpts)
        assert any(e['kind']=='fetched_page' and 'phone' in e['fields'] and '+91 98765 43210' in e['excerpt'] for e in excerpts)
        assert all(e['observed_at']==date.isoformat() for e in excerpts)
        assert not any(e['url'] in (unrelated,token_url) for e in excerpts)
        joined=str(excerpts)
        for prohibited in (SECRET,'secret script','Other private observation','unrelated evidence','Retrieved public page','nonsense-private','<b>','<script>'):
            assert prohibited not in joined
        assert all('source_url' not in e['fields'] or 'name' in e['fields'] for e in excerpts)
        assert all(set(e)=={'url','kind','excerpt','fields','observed_at'} for e in excerpts)
        cache=app.state.live_results[r.json()['run_id']]['leads'][lead['lead_id']]
        assert 'evidence' not in cache


def test_public_evidence_bounded_across_many_verified_candidates():
    from vsph_leads.agent_runtime.verify import public_evidence

    date=datetime(2026,12,20,tzinfo=timezone.utc)
    samples=[Evidence(id=f'source-{i}',tool='search_public',source_url=f'https://site{i}.example.test/',
             excerpt=f'Example Dental public listing {i}',observed_at=date) for i in range(30)]
    public={'name':'Example Dental','source_url':samples[0].source_url}
    urls=[e.source_url for e in samples][:15]
    result=public_evidence(public,{'name':samples},{'name':urls})
    assert len(result)==12
    assert all(e['url'] in urls and e['kind']=='search_snippet' for e in result)
