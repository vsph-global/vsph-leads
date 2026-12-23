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
    store = EvidenceStore()
    runtime = AgentRuntime(provider, 'fake-model', make_tools(), store=store, run_id='run-1')

    result = runtime.run('Find dental clinics in Mumbai')

    assert result.status == 'completed'
    assert result.reason is None
    assert result.steps == 3
    assert result.tool_calls == 2
    assert [e.tool for e in result.evidence] == ['search_public', 'fetch_page']
    assert [e.id for e in store.list('run-1')] == ['fetch_page-1', 'search_public-1']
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
    assert 'search down' in observation['error']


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
    assert result.reason == 'provider_error: HTTP 429'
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
