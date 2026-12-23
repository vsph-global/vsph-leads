"""fetch_page and extract_page tools with SSRF guard and bounded artifacts (Phase 3)."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult
from .runtime import Tool
from .net import get_public, resolve_public

MAX_BYTES = 500_000
MAX_TEXT = 8_000
MAX_LINKS = 50


def validate_public_url(url: str) -> None:
    """Reject non-public targets; real transport also pins and checks the peer."""
    resolve_public(url)


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ''
        self.description = ''
        self._in_title = False
        self._skip = 0
        self.parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('script', 'style', 'noscript'):
            self._skip += 1
        elif tag == 'title':
            self._in_title = True
        elif tag == 'meta' and (attrs.get('name') or '').lower() == 'description':
            self.description = attrs.get('content') or ''
        elif tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript') and self._skip:
            self._skip -= 1
        elif tag == 'title':
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


class PageFetcher:
    """Fetches public pages into bounded in-memory artifacts."""

    def __init__(self, fetch=None, max_bytes: int = MAX_BYTES):
        self.artifacts: dict[str, dict] = {}
        self._fetch = fetch or self._http_fetch
        self.max_bytes = max_bytes

    def _http_fetch(self, url: str) -> tuple[int, str, str, bytes, bool]:
        response = get_public(url, max_bytes=self.max_bytes)
        content_type = response.headers.get('content-type', 'text/html')
        return response.status, content_type, response.url, response.body, response.truncated

    def fetch(self, url: str) -> dict:
        validate_public_url(url)
        status, content_type, final_url, raw, truncated = self._fetch(url)
        validate_public_url(final_url)
        charset = 'utf-8'
        if 'charset=' in content_type:
            content_type, charset = (s.strip() for s in content_type.split('charset=', 1))
        text = raw.decode(charset, errors='replace')
        artifact_id = uuid4().hex
        artifact = {
            'id': artifact_id, 'url': final_url, 'status': status, 'content_type': content_type,
            'truncated': truncated, 'fetched_at': datetime.now(timezone.utc).isoformat(), 'body': text,
        }
        self.artifacts[artifact_id] = artifact
        return artifact

    def extract(self, artifact_id: str) -> dict:
        artifact = self.artifacts.get(artifact_id)
        if artifact is None:
            raise KeyError('unknown artifact')
        if artifact['status'] != 200 or not artifact['content_type'].lower().startswith(('text/html','application/xhtml+xml','text/plain')):
            raise ValueError('No successful text page to extract')
        parser = _TextParser()
        parser.feed(artifact['body'])
        text = ' '.join(' '.join(parser.parts).split())[:MAX_TEXT]
        links = []
        for href in parser.links:
            absolute = urljoin(artifact['url'], href)
            if absolute.startswith(('http://', 'https://')) and absolute not in links:
                links.append(absolute)
            if len(links) >= MAX_LINKS:
                break
        return {
            'artifact_id': artifact_id,
            'url': artifact['url'],
            'title': ' '.join(parser.title.split())[:200],
            'description': parser.description[:500],
            'text': text,
            'links': links,
        }


class FetchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str = Field(min_length=8, max_length=2048)


class ExtractArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    artifact_id: str = Field(min_length=1, max_length=64)


def fetch_tool(fetcher: PageFetcher) -> Tool:
    def handler(args: FetchArgs) -> ToolResult:
        try:
            artifact = fetcher.fetch(args.url)
        except ValueError as exc:
            return ToolResult(status='denied', error=str(exc))
        now = datetime.now(timezone.utc)
        evidence = [Evidence(
            id=uuid4().hex, tool='fetch_page', source_url=artifact['url'],
            excerpt='Retrieved public page (HTTP 200)', observed_at=now,
            payload={'artifact_id': artifact['id'], 'status': artifact['status']},
        )] if artifact['status'] == 200 else []
        return ToolResult(
            data={
                'artifact_id': artifact['id'], 'url': artifact['url'], 'status': artifact['status'],
                'content_type': artifact['content_type'], 'truncated': artifact['truncated'],
            },
            evidence=evidence,
        )

    return Tool(
        'fetch_page',
        'Fetch one public web page. Returns an artifact ID for extract_page and a source URL.',
        FetchArgs, handler,
    )


def extract_tool(fetcher: PageFetcher) -> Tool:
    def handler(args: ExtractArgs) -> ToolResult:
        try:
            page = fetcher.extract(args.artifact_id)
        except KeyError:
            return ToolResult(status='error', error='unknown artifact')
        except ValueError:
            return ToolResult(status='error', error='No successful text page to extract')
        now = datetime.now(timezone.utc)
        evidence = [Evidence(
            id=uuid4().hex, tool='extract_page', source_url=page['url'], excerpt=page['text'],
            observed_at=now, payload={
                'artifact_id': page['artifact_id'], 'title': page['title'],
                'description': page['description'], 'links': page['links'][:20],
            },
        )]
        return ToolResult(data=page, evidence=evidence)

    return Tool(
        'extract_page',
        'Extract bounded text, title, description and links from a fetched page artifact.',
        ExtractArgs, handler,
    )
