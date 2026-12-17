"""fetch_page and extract_page tools with SSRF guard and bounded artifacts (Phase 3)."""
import ipaddress
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult
from .runtime import Tool

MAX_BYTES = 500_000
MAX_TEXT = 8_000
MAX_LINKS = 50


def validate_public_url(url: str) -> None:
    """Reject non-HTTP(S), credentialed and non-global addresses before any fetch."""
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('only http(s) URLs with a host are allowed')
    if parts.username is not None or parts.password is not None:
        raise ValueError('credentialed URLs are not allowed')
    try:
        infos = socket.getaddrinfo(
            parts.hostname, parts.port or (443 if parts.scheme == 'https' else 80),
            proto=socket.IPPROTO_TCP,
        )
    except socket.gaierror as exc:
        raise ValueError('host resolution failed') from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError('non-public address blocked')


class _GuardedRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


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
        req = urllib.request.Request(url, headers={'User-Agent': 'vsph-agent-runtime/0.1'})
        opener = urllib.request.build_opener(_GuardedRedirect)
        try:
            with opener.open(req, timeout=20) as resp:
                raw = resp.read(self.max_bytes + 1)
                truncated = len(raw) > self.max_bytes
                return resp.status, resp.headers.get_content_type(), resp.geturl(), raw[:self.max_bytes], truncated
        except urllib.error.HTTPError as exc:
            return exc.code, 'text/html', url, b'', False

    def fetch(self, url: str) -> dict:
        validate_public_url(url)
        status, content_type, final_url, raw, truncated = self._fetch(url)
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
            excerpt=artifact['body'][:300], observed_at=now,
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
        now = datetime.now(timezone.utc)
        evidence = [Evidence(
            id=uuid4().hex, tool='extract_page', source_url=page['url'], excerpt=page['text'][:500],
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
