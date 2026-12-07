"""LEADS-033: deterministic, offline website screening. No live transport."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

VERSION = '1.0.0'
MAX_FIXTURE = 256 * 1024
REDIRECTS = {301, 302, 303, 307, 308}
BLOCKED = {401, 403, 429}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
ENQUIRY = re.compile(r'\b(contact|enquir(?:y|ies)|inquir(?:y|ies)|get in touch|request a quote)\b', re.I)


def synthetic_url(raw: str) -> str:
    if not isinstance(raw, str) or not raw or len(raw) > 2048 or any(ord(c) <= 32 or ord(c) >= 127 or c == '\\' for c in raw):
        raise ValueError('unsafe URL syntax')
    p = urlsplit(raw)
    if (p.scheme not in {'http', 'https'} or not p.hostname or p.username is not None
            or p.password is not None or p.port not in (None, 443 if p.scheme == 'https' else 80)
            or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+test', p.hostname)):
        raise ValueError('only synthetic .test HTTP(S) destinations with default ports are allowed')
    return urlunsplit((p.scheme, p.hostname, p.path or '/', p.query, ''))


def target_url(base: str, raw: str) -> str:
    if not isinstance(raw, str) or not raw or any(ord(c) <= 32 or ord(c) >= 127 or c == '\\' for c in raw):
        raise ValueError('unsafe target syntax')
    target = synthetic_url(urljoin(base, raw))
    if urlsplit(target)[:2] != urlsplit(base)[:2]:
        raise ValueError('target outside same-origin fixture scope')
    return target


@dataclass(frozen=True)
class Result:
    status: str
    url: str
    excerpt: str
    code: int | None = None
    body: str = ''
    content_type: str = ''


class Replay:
    """Injected records simulate DNS, connected peer and response; no I/O."""
    def __init__(self, pages: dict[str, Any], *, max_redirects: int = 3, timeout_ms: int = 1000,
                 total_ms: int = 5000, max_bytes: int = 32768, total_bytes: int = 131072,
                 max_requests: int = 12, max_links: int = 5):
        caps = ((max_redirects, 0, 5), (timeout_ms, 1, 5000), (total_ms, 1, 20000),
                (max_bytes, 1, 65536), (total_bytes, 1, 262144), (max_requests, 1, 20), (max_links, 1, 10))
        if not isinstance(pages, dict) or len(pages) > 50 or any(type(v) is not int or not lo <= v <= hi for v, lo, hi in caps):
            raise ValueError('invalid replay records or limits')
        self.pages = pages
        self.max_redirects, self.timeout_ms, self.total_ms = max_redirects, timeout_ms, total_ms
        self.max_bytes, self.total_bytes, self.max_requests, self.max_links = max_bytes, total_bytes, max_requests, max_links
        self.requests = self.elapsed_ms = self.bytes = 0

    def fetch(self, url: str) -> Result:
        url = synthetic_url(url)
        seen: set[str] = set()
        for hop in range(self.max_redirects + 1):
            if url in seen:
                return Result('error', url, 'Redirect loop')
            seen.add(url)
            if self.requests >= self.max_requests:
                return Result('not_run', url, 'Request budget exhausted')
            if self.elapsed_ms >= self.total_ms or self.bytes >= self.total_bytes:
                return Result('not_run', url, 'Resource budget exhausted')
            self.requests += 1
            if url not in self.pages:
                return Result('unknown', url, 'No recorded response')
            record = self.pages[url]
            try:
                if not isinstance(record, dict):
                    raise ValueError('response must be an object')
                addresses, peer = record['addresses'], record['peer']
                if not isinstance(addresses, list) or not 1 <= len(addresses) <= 16 or not all(isinstance(a, str) for a in addresses) or not isinstance(peer, str):
                    raise ValueError('invalid recorded destination')
                ips = [ipaddress.ip_address(a) for a in addresses]
                connected = ipaddress.ip_address(peer)
                if any(not a.is_global or a.is_multicast or a.is_reserved or getattr(a, 'scope_id', None) or getattr(a, 'ipv4_mapped', None) is not None for a in [*ips, connected]) or connected not in ips:
                    return Result('blocked', url, 'Recorded DNS/peer violates public-only destination policy')
                code, body, elapsed, content_type = (record[k] for k in ('status', 'body', 'elapsed_ms', 'content_type'))
                if type(code) is not int or not 200 <= code <= 599 or not isinstance(body, str) or type(elapsed) is not int or elapsed < 0 or not isinstance(content_type, str):
                    raise ValueError('invalid recorded response fields')
                size = len(body.encode('utf-8'))
                allowed_ms = min(self.timeout_ms, self.total_ms - self.elapsed_ms)
                self.elapsed_ms += min(elapsed, allowed_ms)
                if elapsed > allowed_ms:
                    return Result('error', url, 'Simulated timeout / time budget exceeded')
                allowed_bytes = min(self.max_bytes, self.total_bytes - self.bytes)
                self.bytes += min(size, allowed_bytes)
                if size > allowed_bytes:
                    return Result('error', url, 'Response byte budget exceeded')
                if code in REDIRECTS:
                    if not isinstance(record.get('location'), str) or not record['location']:
                        raise ValueError('missing redirect location')
                    try:
                        target = target_url(url, record['location'])
                    except ValueError:
                        return Result('blocked', url, 'Unsafe or out-of-scope redirect denied')
                    if hop == self.max_redirects:
                        return Result('error', url, 'Redirect limit exceeded')
                    url = target
                    continue
                status = 'blocked' if code in BLOCKED else 'pass' if 200 <= code < 300 else 'error'
                return Result(status, url, f'Recorded HTTP {code}', code, body, content_type)
            except (KeyError, ValueError, UnicodeError):
                return Result('error', url, 'Malformed recorded response')
        raise AssertionError('unreachable redirect state')


class Page(HTMLParser):
    """Small static markup heuristic; not a rendered DOM or CSS visibility test."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.titles: list[str] = []
        self.descriptions: list[str] = []
        self.headings: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.enquiry_forms = 0
        self.text = ''
        self.html = False
        self.anchor: tuple[str, str] | None = None
        self.base = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        hidden = (any(h for _, h in self.stack) or tag in {'script', 'style', 'template', 'noscript'}
                  or 'hidden' in a or a.get('aria-hidden') == 'true' or bool(re.search(r'display\s*:\s*none|visibility\s*:\s*hidden', a.get('style') or '', re.I)))
        if tag not in VOID:
            if len(self.stack) >= 128:
                raise ValueError('static markup nesting cap exceeded')
            self.stack.append((tag, hidden))
        if hidden:
            return
        if tag == 'html':
            self.html = True
        elif tag == 'base' and a.get('href'):
            self.base = True
        elif tag == 'title':
            self.titles.append('')
        elif tag == 'meta' and (a.get('name') or '').lower() == 'description':
            self.descriptions.append(a.get('content') or '')
        elif tag == 'h1':
            self.headings.append('')
        elif tag == 'a' and a.get('href'):
            self.anchor = (a['href'] or '', a.get('aria-label') or '')
        elif tag == 'form':
            label = ' '.join(a.get(k) or '' for k in ('aria-label', 'id', 'action'))
            if ENQUIRY.search(label.replace('-', ' ').replace('_', ' ')):
                self.enquiry_forms += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == 'a' and self.anchor is not None and any(t == 'a' and not h for t, h in self.stack):
            self.links.append(self.anchor)
            self.anchor = None
        for i in range(len(self.stack)-1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if any(h for _, h in self.stack):
            return
        tags = {t for t, _ in self.stack}
        if 'title' in tags and self.titles:
            self.titles[-1] += data
        if 'h1' in tags and self.headings:
            self.headings[-1] += data
        if 'body' in tags:
            self.text += data
        if 'a' in tags and self.anchor is not None:
            self.anchor = (self.anchor[0], self.anchor[1] + data)


def audit(candidate_id: str, website_url: str, captured_at: str, replay: Replay) -> dict[str, Any]:
    if not isinstance(candidate_id, str) or not re.fullmatch(r'synthetic-[a-zA-Z0-9_-]{1,64}', candidate_id):
        raise ValueError('synthetic candidate ID required')
    if not isinstance(captured_at, str) or datetime.fromisoformat(captured_at).utcoffset() != timedelta(0):
        raise ValueError('capture time must be UTC')
    website_url = synthetic_url(website_url)
    observations: list[dict[str, Any]] = []

    def add(check: str, status: str, source: str, excerpt: str, *limits: str) -> None:
        observations.append(dict(evidence_id=f'e-{check.lower()}-{len(observations)+1:02d}', check_id=check,
                                 status=status, source_url=source, captured_at=captured_at, excerpt=excerpt[:512],
                                 limitations=['Synthetic recorded responses; not live measurements.', *limits]))

    home = replay.fetch(website_url)
    add('A-01', home.status, home.url, home.excerpt, 'Homepage reachability only; no site-wide health claim.')
    if home.status == 'pass' and home.content_type.split(';')[0].strip().lower() == 'text/html':
        page = Page()
        try:
            page.feed(home.body)
            page.close()
        except (ValueError, AssertionError):
            page = Page()
        if not page.html or not page.text.strip():
            for check in ('A-04', 'A-07', 'A-10'):
                add(check, 'unknown', home.url, 'No usable static HTML body text', 'Malformed or dynamic page; rendering not performed.')
        else:
            problems = []
            for name, values in [('title', page.titles), ('description', page.descriptions)]:
                if len(values) != 1 or not any(v.strip() for v in values):
                    problems.append(f'{name}: expected one nonempty value, observed {len(values)}')
            if not any(h.strip() for h in page.headings):
                problems.append('No nonempty H1 in static markup')
            add('A-04', 'finding' if problems else 'pass', home.url, '; '.join(problems) or 'One nonempty title and description; nonempty H1 present', 'Homepage markup heuristic only; not a search ranking assessment.')
            targets: list[str] = []
            skipped = 0
            enquiry = []
            for href, label in page.links:
                if not label.strip():
                    continue
                if href.lower().startswith(('mailto:', 'tel:')):
                    scheme, value = href.split(':', 1)
                    valid = (re.fullmatch(r'[^\s@?]+@[^\s@?]+\.[^\s@?]+', value.split('?')[0])
                             if scheme.lower() == 'mailto' else re.fullmatch(r'\+?[0-9(). -]{5,32}', value))
                    if valid:
                        enquiry.append('Labeled public mail/telephone link')
                    continue
                if href.startswith('#'):
                    continue
                try:
                    target = target_url(home.url, href)
                except ValueError:
                    skipped += 1
                    continue
                if not page.base and (ENQUIRY.search(label) or ENQUIRY.search(urlsplit(target).path.replace('-', ' '))):
                    enquiry.append('Labeled enquiry navigation link')
                if target != home.url and target not in targets:
                    targets.append(target)
            if page.enquiry_forms:
                enquiry.append('Static form element with enquiry label or action present')
            if page.base:
                add('A-07', 'unknown', home.url, 'HTML base URL present; navigation not resolved', 'Base handling out of scope.')
            elif not targets:
                add('A-07', 'unknown', home.url, 'No eligible same-origin navigation targets', f'{skipped} out-of-scope targets skipped.')
            else:
                for target in targets[:replay.max_links]:
                    result = replay.fetch(target)
                    status = 'finding' if result.code in {404, 410} else result.status
                    add('A-07', status, result.url, result.excerpt, f'Sampled target: {target}', 'One recorded status; temporary failure possible.')
                if len(targets) > replay.max_links or skipped:
                    add('A-07', 'not_run', home.url, f'{max(0, len(targets)-replay.max_links)} over sample cap; {skipped} outside scope')
            add('A-10', 'pass' if enquiry else 'unknown' if page.base else 'finding', home.url,
                '; '.join(dict.fromkeys(enquiry)) or 'No static enquiry path identified on sampled homepage',
                'Markup presence only; CSS visibility, channel ownership, deliverability and form operation not verified.')
    for n in range(1, 15):
        check = f'A-{n:02d}'
        if not any(o['check_id'] == check for o in observations):
            add(check, 'not_run', home.url, 'Check not performed', 'Outside static probe scope or prerequisite HTML unavailable.')
    return dict(schema_version=1, candidate_id=candidate_id, website_url=website_url, observations=observations)


def decode_fixture(data: bytes) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate fixture key')
            result[key] = value
        return result

    def reject_constant(value: str) -> Any:
        raise ValueError('nonfinite fixture value')

    return json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', required=True, type=Path)
    parser.add_argument('--url', required=True)
    args = parser.parse_args()
    started = perf_counter()
    try:
        with args.fixture.open('rb') as stream:
            data = stream.read(MAX_FIXTURE + 1)
        if len(data) > MAX_FIXTURE:
            raise ValueError('fixture exceeds byte cap')
        fixture = decode_fixture(data)
        if not isinstance(fixture, dict) or set(fixture) != {'candidate_id', 'captured_at', 'responses'}:
            raise ValueError('invalid fixture fields')
        replay = Replay(fixture['responses'])
        result = audit(fixture['candidate_id'], args.url, fixture['captured_at'], replay)
        print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
        print(json.dumps(dict(tool_version=VERSION, python=sys.version.split()[0], requests=replay.requests,
                              simulated_elapsed_ms=replay.elapsed_ms, simulated_body_bytes=replay.bytes,
                              replay_wall_ms=round((perf_counter()-started)*1000, 3), live_requests=0)), file=sys.stderr)
        return 0
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        print(f'Invalid fixture or URL: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
