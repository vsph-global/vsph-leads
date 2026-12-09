"""Bounded synthetic HTTP replay. Deliberately no DNS, sockets or live client."""
from dataclasses import dataclass
from ipaddress import ip_address
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

from .campaign_fixtures import BY_TARGET

TARGET = 'https://aster.example.test/'
APPROVED_TARGETS = frozenset((TARGET, *BY_TARGET))
POLICY_VERSION = 'synthetic-http-v1'
PATHS = {'/', '/home', '/services', '/contact', '/about'}
REDIRECTS = {301, 302, 303, 307, 308}


def validated_url(raw: str) -> str:
    if not isinstance(raw, str) or not 0 < len(raw) <= 2048 or any(
        ord(c) <= 32 or ord(c) >= 127 or c == '\\' for c in raw
    ):
        raise ValueError('Unsafe URL syntax')
    p = urlsplit(raw)
    host = p.hostname or ''
    if (p.scheme not in ('http', 'https') or p.username is not None or p.password is not None
            or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+test', host)
            or p.port not in (None, 443 if p.scheme == 'https' else 80)):
        raise ValueError('Only synthetic HTTP(S) hosts with default ports allowed')
    if p.netloc.lower() not in (host, f'{host}:{443 if p.scheme == "https" else 80}'):
        raise ValueError('Invalid authority')
    return urlunsplit((p.scheme, host, p.path or '/', p.query, ''))


def scoped_url(raw: str, base: str = TARGET, *, scope: str = TARGET) -> str:
    if scope not in APPROVED_TARGETS:
        raise ValueError('Unapproved synthetic fixture scope')
    if not raw or any(ord(c) <= 32 or ord(c) >= 127 or c == '\\' for c in raw):
        raise ValueError('Unsafe target')
    target = validated_url(urljoin(base, raw))
    p = urlsplit(target)
    if p[:2] != urlsplit(scope)[:2] or p.path not in PATHS or p.query:
        raise ValueError('Outside approved fixture page plan')
    return target


def public_peer(addresses: tuple[str, ...], peer: str) -> bool:
    try:
        if not 1 <= len(addresses) <= 16:
            return False
        ips = [ip_address(a) for a in addresses]
        connected = ip_address(peer)
        return connected in ips and all(
            a.is_global and not a.is_multicast and not a.is_reserved
            and not getattr(a, 'scope_id', None)
            and getattr(a, 'ipv4_mapped', None) is None
            and getattr(a, 'sixtofour', None) is None
            and getattr(a, 'teredo', None) is None
            for a in [*ips, connected]
        )
    except ValueError:
        return False


@dataclass(frozen=True)
class RecordedResponse:
    code: int = 200
    body: str = ''
    content_type: str = 'text/html'
    addresses: tuple[str, ...] = ('93.184.216.34',)
    peer: str = '93.184.216.34'
    elapsed_ms: int = 20
    location: str | None = None
    encoding: str = 'identity'
    robots_allowed: bool = True
    source_allowed: bool = True
    robots_meta_header: str = ''


@dataclass(frozen=True)
class Result:
    status: str
    url: str
    detail: str
    code: int | None = None
    body: str | None = None
    chain: tuple[str, ...] = ()
    robots_meta_header: str = ''


class Replay:
    """Sequential immutable records; peer is a simulation, not OS egress proof."""
    def __init__(self, pages: dict[str, RecordedResponse], request_limit: int = 8, *, target: str = TARGET):
        if target not in APPROVED_TARGETS:
            raise ValueError('Unapproved synthetic fixture target')
        self.target = target
        if type(request_limit) is not int or not 0 <= request_limit <= 12 or len(pages) > 16:
            raise ValueError('Invalid replay bounds')
        self.pages = dict(pages)
        self.request_limit = request_limit
        self.requests = self.elapsed_ms = self.bytes = 0

    def fetch(self, raw: str) -> Result:
        try:
            url = scoped_url(raw, self.target, scope=self.target)
        except ValueError:
            return Result('blocked', self.target, 'Target outside synthetic destination policy')
        chain: list[str] = []
        for hop in range(4):
            if url in chain:
                return Result('error', url, 'Redirect loop', chain=tuple(chain))
            chain.append(url)
            record = self.pages.get(url)
            if record is None:
                return Result('unknown', url, 'No recorded response', chain=tuple(chain))
            if not record.source_allowed or not record.robots_allowed:
                return Result('blocked', url, 'Recorded source or robots policy denied', chain=tuple(chain))
            if not public_peer(record.addresses, record.peer):
                return Result('blocked', url, 'Recorded DNS/peer violates public-only policy', chain=tuple(chain))
            if self.requests >= self.request_limit or self.elapsed_ms >= 5000 or self.bytes >= 131072:
                return Result('not_run', url, 'Recorded resource budget exhausted', chain=tuple(chain))
            self.requests += 1
            if not 200 <= record.code <= 599 or record.elapsed_ms < 0:
                return Result('error', url, 'Malformed recording', chain=tuple(chain))
            time_cap = min(1000, 5000 - self.elapsed_ms)
            self.elapsed_ms += min(time_cap, record.elapsed_ms)
            if record.elapsed_ms > time_cap:
                return Result('error', url, 'Recorded timeout', chain=tuple(chain))
            if record.encoding != 'identity':
                return Result('error', url, 'Compressed response unsupported; decoding disabled', chain=tuple(chain))
            byte_cap = min(32768, 131072 - self.bytes)
            # A string with more characters than the cap cannot fit as UTF-8.
            if len(record.body) > byte_cap:
                self.bytes += byte_cap
                return Result('error', url, 'Recorded response exceeds byte cap', chain=tuple(chain))
            try:
                size = len(record.body.encode('utf-8'))
            except UnicodeError:
                return Result('error', url, 'Invalid recorded text', chain=tuple(chain))
            self.bytes += min(size, byte_cap)
            if size > byte_cap:
                return Result('error', url, 'Recorded response exceeds byte cap', chain=tuple(chain))
            if record.code in REDIRECTS:
                try:
                    target = scoped_url(record.location or '', url, scope=self.target)
                except ValueError:
                    return Result('blocked', url, 'Unsafe or out-of-scope redirect denied', record.code, chain=tuple(chain))
                if hop == 3:
                    return Result('error', url, 'Redirect limit exceeded', record.code, chain=tuple(chain))
                url = target
                continue
            status = 'blocked' if record.code in (401, 403, 429) else 'pass' if 200 <= record.code < 300 else 'error'
            body = record.body if status == 'pass' and record.content_type.split(';')[0].strip().lower() == 'text/html' else None
            return Result(status, url, f'Recorded HTTP {record.code}', record.code, body, tuple(chain),
                          record.robots_meta_header[:200])
        raise AssertionError('Unreachable')
