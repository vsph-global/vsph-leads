"""Tool tests: search normalization, SSRF guard, fetch/extract, browser guard (Phases 2-4)."""
import pytest

from vsph_leads.agent_runtime.browser import PageBrowser, browser_tool
from vsph_leads.agent_runtime.contracts import ToolResult
from vsph_leads.agent_runtime.fetch import PageFetcher, extract_tool, fetch_tool, validate_public_url
from vsph_leads.agent_runtime.search import SearchArgs, search_tool


class FakeAdapter:
    def search(self, query, limit=15):
        return [
            {'rank': 1, 'title': 'Example Dental', 'url': 'https://example.test/a', 'snippet': 'Dental clinic'},
            {'rank': 2, 'title': 'Second', 'url': 'https://example.test/b', 'snippet': 'Another'},
        ][:limit]


def test_search_tool_normalizes_and_emits_evidence():
    tool = search_tool(FakeAdapter())
    result = tool.handler(SearchArgs(query='dentists mumbai', limit=2))

    assert result.status == 'ok'
    assert result.data['results'][0]['url'] == 'https://example.test/a'
    assert len(result.evidence) == 2
    assert result.evidence[0].source_url == 'https://example.test/a'
    assert result.evidence[0].excerpt == 'Dental clinic'
    assert SearchArgs(query='dentists mumbai').limit == 15


def test_search_args_reject_bad_input():
    with pytest.raises(Exception):
        SearchArgs(query='x', limit=1)
    with pytest.raises(Exception):
        SearchArgs(query='dentists', extra=1)
    with pytest.raises(Exception):
        SearchArgs(query='dentists', limit=16)


@pytest.mark.parametrize('url', [
    'http://127.0.0.1/', 'http://localhost/', 'http://169.254.169.254/latest',
    'http://10.0.0.1/', 'file:///etc/passwd', 'http://user:pass@example.com/',
])
def test_validate_public_url_blocks_local_and_non_http(url):
    with pytest.raises(ValueError):
        validate_public_url(url)


def test_fetch_and_extract_bounded(monkeypatch):
    monkeypatch.setattr('vsph_leads.agent_runtime.fetch.validate_public_url', lambda url: None)
    html = (
        '<html><head><title>Example Dental</title>'
        '<meta name="description" content="Family dentistry"></head>'
        '<body><script>alert(1)</script><p>Best dental clinic in Mumbai.</p>'
        '<a href="/contact">Contact</a></body></html>'
    ).encode()

    def fake_fetch(url):
        return 200, 'text/html', url, html, False

    fetcher = PageFetcher(fetch=fake_fetch)
    fetched = fetch_tool(fetcher).handler(type('A', (), {'url': 'https://example.test/a'})())

    assert fetched.status == 'ok'
    assert fetched.evidence[0].source_url == 'https://example.test/a'
    artifact_id = fetched.data['artifact_id']

    extracted = extract_tool(fetcher).handler(type('A', (), {'artifact_id': artifact_id})())

    assert extracted.status == 'ok'
    assert extracted.data['title'] == 'Example Dental'
    assert extracted.data['description'] == 'Family dentistry'
    assert 'Best dental clinic in Mumbai.' in extracted.data['text']
    assert 'alert' not in extracted.data['text']
    assert 'https://example.test/contact' in extracted.data['links']
    assert extracted.evidence[0].excerpt


def test_extract_unknown_artifact_is_error():
    result = extract_tool(PageFetcher()).handler(type('A', (), {'artifact_id': 'missing'})())
    assert result.status == 'error'


def test_fetch_denies_private_url():
    result = fetch_tool(PageFetcher()).handler(type('A', (), {'url': 'http://127.0.0.1/'})())
    assert result.status == 'denied'


def test_browser_guard_and_wrapper(monkeypatch):
    monkeypatch.setattr('vsph_leads.agent_runtime.browser.validate_public_url', lambda url: None)
    browser = PageBrowser(open_page=lambda url: {'url': url, 'status': 200, 'title': 'T', 'text': 'Hello'})
    result = browser_tool(browser).handler(type('A', (), {'url': 'https://example.test/a'})())

    assert isinstance(result, ToolResult)
    assert result.status == 'ok'
    assert result.data['title'] == 'T'
    assert result.evidence[0].source_url == 'https://example.test/a'


def test_browser_denies_private_url():
    result = browser_tool(PageBrowser()).handler(type('A', (), {'url': 'http://localhost/'})())
    assert result.status == 'denied'


def test_search_page_uses_bounded_searxng_parameter(monkeypatch):
    import io
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlsplit
    from vsph_leads.agent_runtime.search import SearxngSearch
    seen = []
    def open_response(req, **kwargs):
        seen.append(parse_qs(urlsplit(req.full_url).query))
        return io.BytesIO(b'{"results":[{"title":"Page two","url":"https://page-two.test/","content":"Fixture"}]}')
    monkeypatch.setattr('urllib.request.build_opener', lambda *a:SimpleNamespace(open=open_response))
    result = search_tool(SearxngSearch()).handler(SearchArgs(query='fixture clinics',page=2))
    assert result.data['page']==2
    assert seen[0]=={'q':['fixture clinics'],'format':['json'],'pageno':['2']}
    assert result.evidence[0].source_url=='https://page-two.test/'
    with pytest.raises(Exception):
        SearchArgs(query='fixture clinics',page=6)
