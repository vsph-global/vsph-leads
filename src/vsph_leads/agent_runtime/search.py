"""search_public tool with a local SearXNG JSON adapter (Phase 2)."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult, SearchBackendUnavailable
from .runtime import Tool


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=3, max_length=240)
    limit: int = Field(default=15, ge=1, le=15)
    page: int = Field(default=1, ge=1, le=5)


class SearxngSearch:
    """SearXNG JSON API adapter; returns normalized results only."""

    def __init__(self, base_url: str = 'http://127.0.0.1:8888', timeout: int = 20):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout

    def search(self, query: str, limit: int = 15, page: int = 1) -> list[dict]:
        try:
            if type(page) is not int or not 1 <= page <= 5:
                raise ValueError('Invalid search page')
            params = {'q': query, 'format': 'json'}
            if page > 1:
                params['pageno'] = page
            url = self.base_url + '/search?' + urllib.parse.urlencode(params)
            req = urllib.request.Request(url, headers={'User-Agent': 'vsph-agent-runtime/0.1'})
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *args, **kwargs):
                    raise SearchBackendUnavailable('Search backend redirect rejected.')
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            with opener.open(req, timeout=self.timeout) as resp:
                body = resp.read(2*1024*1024+1)
                if len(body) > 2*1024*1024:
                    raise ValueError('Search response is too large')
                data = json.loads(body.decode('utf-8'))
            if not isinstance(data, dict) or not isinstance(data.get('results'), list):
                raise ValueError('Malformed search result')
            results = []
            for rank, item in enumerate(data['results'][:limit], 1):
                if not isinstance(item, dict):
                    continue
                results.append({
                    'rank': rank,
                    'title': str(item.get('title') or '')[:200],
                    'url': str(item.get('url') or '')[:2048],
                    'snippet': str(item.get('content') or '')[:500],
                })
            return results
        except (OSError, ValueError, TypeError) as exc:
            raise SearchBackendUnavailable('Search service unavailable or JSON endpoint disabled.') from None


def search_tool(adapter) -> Tool:
    def handler(args: SearchArgs) -> ToolResult:
        results = (adapter.search(args.query, args.limit) if args.page == 1 else
                   adapter.search(args.query, args.limit, page=args.page))
        now = datetime.now(timezone.utc)
        evidence = [
            Evidence(
                id=uuid4().hex, tool='search_public', source_url=r['url'], excerpt=r['snippet'],
                observed_at=now, payload=r,
            )
            for r in results if r['url']
        ]
        return ToolResult(data={'query': args.query, 'page': args.page, 'results': results}, evidence=evidence)

    return Tool(
        'search_public',
        'Search the public web for businesses and pages (up to 15 results per call). Use a new page or query for distinct results; returns titles, URLs and snippets.',
        SearchArgs, handler,
    )
