"""Fake-provider contract tests for the agent runtime skeleton (Phase 1)."""
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field

from vsph_leads.agent_runtime.contracts import (
    ActionProposal,
    Evidence,
    ModelResponse,
    ProviderError,
    RunLimits,
    ToolResult,
)
from vsph_leads.agent_runtime.runtime import AgentRuntime, EvidenceStore, Tool


class ScriptedProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def complete(self, request):
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=1)


class FetchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str = Field(min_length=1)


def evidence(tool: str, url: str | None = None, excerpt: str = '') -> Evidence:
    return Evidence(
        id=f'{tool}-1', tool=tool, source_url=url, excerpt=excerpt,
        observed_at=datetime(2026, 12, 17, tzinfo=timezone.utc), payload={'ok': True},
    )


def make_tools(*, empty: bool = False, fail: bool = False):
    def search(args):
        if fail:
            raise RuntimeError('search down')
        return ToolResult(
            data={'count': 1},
            evidence=[] if empty else [evidence('search_public', 'https://example.test/a', 'result')],
        )

    def fetch(args):
        return ToolResult(data={'title': 'Example'}, evidence=[evidence('fetch_page', args.url, 'page')])

    return [
        Tool('search_public', 'Search the public web.', SearchArgs, search),
        Tool('fetch_page', 'Fetch a public page.', FetchArgs, fetch),
    ]


def test_search_fetch_report_with_persisted_evidence():
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'dentists mumbai'})]),
        ModelResponse(actions=[ActionProposal(tool='fetch_page', args={'url': 'https://example.test/a'})]),
        ModelResponse(final={'leads': [{'name': 'Example Dental', 'source_url': 'https://example.test/a'}]}),
    ])
    with EvidenceStore() as store:
        runtime = AgentRuntime(provider, 'fake-model', make_tools(), store=store, run_id='run-1')
        result = runtime.run('Find dental clinics in Mumbai')
        assert [e.id for e in store.list('run-1')] == ['fetch_page-1', 'search_public-1']

    assert result.status == 'completed'
    assert result.reason is None
    assert result.steps == 3
    assert result.tool_calls == 2
    assert [e.tool for e in result.evidence] == ['search_public', 'fetch_page']
    # Step 3 sees the tool observations and the declared tool specs.
    third = provider.requests[2]
    assert third.tools[0].name == 'search_public'
    assert any(m['role'] == 'tool' and m['tool'] == 'fetch_page' for m in third.messages)


def test_invalid_args_and_unknown_tool_are_denied_observations():
    provider = ScriptedProvider([
        ModelResponse(actions=[
            ActionProposal(tool='search_public', args={}),
            ActionProposal(tool='rm_rf', args={}),
        ]),
        ModelResponse(final={'leads': []}),
    ])
    runtime = AgentRuntime(provider, 'fake-model', make_tools())

    result = runtime.run('Find dental clinics')

    assert result.status == 'completed'
    assert result.tool_calls == 0
    observations = [m for m in provider.requests[1].messages if m['role'] == 'tool']
    assert [o['status'] for o in observations] == ['denied', 'denied']
    assert 'invalid args' in observations[0]['error']
    assert 'unknown tool' in observations[1]['error']
    assert all(o['data'] == {} and o['evidence'] == [] for o in observations)


def test_tool_error_is_observation_not_crash():
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'x'})]),
        ModelResponse(final={'leads': []}),
    ])
    runtime = AgentRuntime(provider, 'fake-model', make_tools(fail=True))

    result = runtime.run('Find dental clinics')

    assert result.status == 'completed'
    assert result.tool_calls == 1
    observation = [m for m in provider.requests[1].messages if m['role'] == 'tool'][0]
    assert observation['status'] == 'error'
    assert observation['error'] == 'tool execution failed'
    assert 'search down' not in str(provider.requests[1].messages)


def test_step_budget_stops_run():
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'x'})]),
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'x'})]),
    ])
    runtime = AgentRuntime(provider, 'fake-model', make_tools(), limits=RunLimits(max_steps=2))

    result = runtime.run('Find dental clinics')

    assert result.status == 'failed'
    assert result.reason == 'step_budget'
    assert len(provider.requests) == 2


def test_tool_budget_stops_run():
    provider = ScriptedProvider([
        ModelResponse(actions=[
            ActionProposal(tool='search_public', args={'query': 'a'}),
            ActionProposal(tool='search_public', args={'query': 'b'}),
        ]),
    ])
    runtime = AgentRuntime(provider, 'fake-model', make_tools(), limits=RunLimits(max_tool_calls=1))

    result = runtime.run('Find dental clinics')

    assert result.status == 'failed'
    assert result.reason == 'tool_budget'
    assert result.tool_calls == 1


def test_no_progress_stops_run():
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'x'})]),
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query': 'x'})]),
    ])
    runtime = AgentRuntime(provider, 'fake-model', make_tools(empty=True), limits=RunLimits(max_no_progress=2))

    result = runtime.run('Find dental clinics')

    assert result.status == 'failed'
    assert result.reason == 'no_progress'


def test_provider_error_fails_without_fallback():
    provider = ScriptedProvider([ProviderError('HTTP 429')])
    runtime = AgentRuntime(provider, 'fake-model', make_tools())

    result = runtime.run('Find dental clinics')

    assert result.status == 'failed'
    assert result.reason == 'provider_rate_limited'
    assert result.events[-1]['error'] == 'provider_rate_limited'
    assert len(provider.requests) == 1


def test_cancellation_before_model_call():
    provider = ScriptedProvider([])
    runtime = AgentRuntime(provider, 'fake-model', make_tools())

    result = runtime.run('Find dental clinics', cancel=lambda: True)

    assert result.status == 'cancelled'
    assert result.steps == 0
    assert provider.requests == []

def test_unavailable_search_service_stops_before_another_model_request(monkeypatch):
    from types import SimpleNamespace
    from vsph_leads.agent_runtime.search import SearxngSearch, search_tool
    def fail(*args, **kwargs):
        raise OSError('secret diagnostic from search backend')
    monkeypatch.setattr('urllib.request.build_opener', lambda *a: SimpleNamespace(open=fail))
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query':'dental clinics'})])
    ])
    result = AgentRuntime(provider, 'fixture', [search_tool(SearxngSearch())]).run('Find dental clinics')
    assert result.status == 'failed' and result.reason == 'search_unavailable'
    assert len(provider.requests) == 1
    assert 'secret diagnostic' not in result.model_dump_json()

def test_runtime_denied_tool_observation_serializes_for_native_and_json_adapters(monkeypatch):
    from vsph_leads.agent_runtime.providers import OpenAICompatProvider, GeminiProvider
    # Exercise the real serializer for both provider families; no network.
    scripts = [
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'private':'sensitive-invalid-argument'}),
                               ActionProposal(tool='unknown', args={})]),
        ModelResponse(final={'leads': []}),
    ]
    serializers = [
        (OpenAICompatProvider('fixture','https://model.test','fixture', mode='native'), '_messages'),
        (OpenAICompatProvider('fixture','https://model.test','fixture', mode='json'), '_messages'),
        (GeminiProvider('fixture','https://model.test','fixture', mode='native'), '_contents'),
        (GeminiProvider('fixture','https://model.test','fixture', mode='json'), '_contents'),
    ]
    for adapter, serialize in serializers:
        provider = ScriptedProvider(scripts)
        result = AgentRuntime(provider, 'fixture', make_tools()).run('Find clinics')
        assert result.status == 'completed'
        encoded = getattr(adapter, serialize)(provider.requests[1])
        assert 'invalid args' in str(encoded) and 'unknown tool' in str(encoded)
        # Input arguments themselves are the provider's own prior message,
        # but the denied observation must not echo them as a diagnostic.
        denied = [m for m in provider.requests[1].messages if m['role']=='tool']
        assert all('sensitive-invalid-argument' not in str(m) for m in denied)


def test_default_runtime_does_not_open_duplicate_evidence_database(monkeypatch):
    def unwanted(*args, **kwargs):
        raise AssertionError('Unexpected duplicate evidence DB')
    monkeypatch.setattr('vsph_leads.agent_runtime.runtime.sqlite3.connect', unwanted)
    provider = ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public', args={'query':'clinics'})]),
        ModelResponse(final={'leads': []}),
    ])
    result = AgentRuntime(provider, 'fixture', make_tools()).run('Find clinics')
    assert len(result.evidence) == 1


def test_explicit_store_batches_evidence_and_closes():
    import sqlite3
    import pytest
    first = evidence('search_public')
    second = evidence('fetch_page')
    with EvidenceStore() as store:
        store.save_many('run', [first, second])
        assert len(store.list('run')) == 2
        store.save_many('run', [])
        assert len(store.list('run')) == 2
    with pytest.raises(sqlite3.ProgrammingError):
        store.list('run')


def test_cancel_after_provider_response_discards_final():
    from threading import Event
    signal = Event()
    provider = ScriptedProvider([])
    def complete(_request):
        signal.set()
        return ModelResponse(final={'leads':[{'name':'must not publish'}]})
    provider.complete = complete
    result = AgentRuntime(provider,'fixture',make_tools()).run('Find clinics',cancel=signal.is_set)
    assert result.status=='cancelled' and result.final is None


def test_cancel_during_tool_prevents_other_tools_and_new_model_request():
    from threading import Event
    signal=Event();called=[]
    def slow_search(args):
        called.append('search')
        signal.set()
        return ToolResult(data={'count':1},evidence=[evidence('search_public','https://example.test/')])
    def other_tool(args):
        raise AssertionError('Must not execute another tool after cancellation.')
    provider=ScriptedProvider([ModelResponse(actions=[
        ActionProposal(tool='search_public',args={'query':'clinics'}),
        ActionProposal(tool='fetch_page',args={'url':'https://example.test/'}),
    ])])
    runtime=AgentRuntime(provider,'fixture',[
        Tool('search_public','Search the public web',SearchArgs,slow_search),
        Tool('fetch_page','Fetch a public page',FetchArgs,other_tool),
    ])
    result=runtime.run('Find clinics',cancel=signal.is_set)
    assert result.status=='cancelled' and result.final is None
    assert not result.evidence and called==['search']
    assert len(provider.requests)==1


def test_search_no_results_distinct_from_no_progress():
    from vsph_leads.agent_runtime.search import search_tool
    class EmptySearch:
        def search(self,query,limit=15):
            return []
    provider=ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':'software developer hiring'})]),
        ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':'software engineer careers'})]),
    ])
    result=AgentRuntime(provider,'fixture',[search_tool(EmptySearch())]).run('Hiring for software developers')
    assert result.status=='failed' and result.reason=='search_no_results'
    assert not result.evidence and len(provider.requests)==2


def test_repeated_identical_public_search_evidence_does_not_reset_progress():
    from vsph_leads.agent_runtime.search import search_tool
    class RepeatedSearch:
        def search(self,query,limit=15,page=1):
            return [{'url':'https://example.test/a','title':'Example Dental','snippet':'Example Dental','rank':page}]
    provider=ScriptedProvider([
        ModelResponse(actions=[ActionProposal(tool='search_public',args={'query':'dental clinics','page':page})])
        for page in (1,2,3)
    ])
    result=AgentRuntime(provider,'fixture',[search_tool(RepeatedSearch())]).run('Find dentists')
    assert result.status=='failed' and result.reason=='no_progress'
    assert len(provider.requests)==3
