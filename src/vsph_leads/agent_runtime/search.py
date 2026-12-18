"""search_public tool with a local SearXNG JSON adapter (Phase 2)."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult
from .runtime import Tool


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=3, max_length=240)
    limit: int = Field(default=10, ge=1, le=10)


class SearxngSearch:
    """SearXNG JSON API adapter; returns normalized results only."""

    def __init__(self, base_url: str = 'http://127.0.0.1:8888', timeout: int = 20):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout

    def search(self, query: str, limit: int = 10) -> list[dict]:
        url = self.base_url + '/search?' + urllib.parse.urlencode({'q': query, 'format': 'json'})
        req = urllib.request.Request(url, headers={'User-Agent': 'vsph-agent-runtime/0.1'})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        results = []
        for rank, item in enumerate((data.get('results') or [])[:limit], 1):
            results.append({
                'rank': rank,
                'title': str(item.get('title') or '')[:200],
                'url': str(item.get('url') or '')[:2048],
                'snippet': str(item.get('content') or '')[:500],
            })
        return results


def search_tool(adapter) -> Tool:
    def handler(args: SearchArgs) -> ToolResult:
        results = adapter.search(args.query, args.limit)
        now = datetime.now(timezone.utc)
        evidence = [
            Evidence(
                id=uuid4().hex, tool='search_public', source_url=r['url'], excerpt=r['snippet'],
                observed_at=now, payload=r,
            )
            for r in results if r['url']
        ]
        return ToolResult(data={'query': args.query, 'results': results}, evidence=evidence)

    return Tool(
        'search_public',
        'Search the public web for businesses and pages. Returns ranked titles, URLs and snippets.',
        SearchArgs, handler,
    )
