"""Bounded public GET transport. Resolve once and connect to that exact public IP.

The user's local provider credentials stay outside these requests. No environment
proxy, cookies, authorization headers, redirects to non-public hosts, or DNS
re-resolution between validation and connection are used.
"""
from __future__ import annotations

from dataclasses import dataclass
import http.client
import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return bool(ip.is_global and not (
        ip.is_multicast or ip.is_reserved or ip.is_unspecified or ip.is_loopback
        or ip.is_link_local or ip.is_private
    ))


def resolve_public(url: str) -> tuple[str, int, list[tuple]]:
    if not isinstance(url, str) or any(ord(c) <= 32 or ord(c) == 127 or c == "\\" for c in url):
        raise ValueError('invalid URL characters')
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('only http(s) URLs with a host are allowed')
    if parts.username is not None or parts.password is not None:
        raise ValueError('credentialed URLs are not allowed')
    host = parts.hostname.rstrip('.')
    if '%' in host or host.casefold() == 'localhost' or host.casefold().endswith(('.localhost', '.local', '.internal')):
        raise ValueError('non-public address blocked')
    port = parts.port or (443 if parts.scheme == 'https' else 80)
    if port != (443 if parts.scheme == 'https' else 80):
        raise ValueError('only standard public HTTP(S) ports are allowed')
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as exc:
        raise ValueError('host resolution failed') from exc
    if not infos or any(not _is_public(info[4][0]) for info in infos):
        raise ValueError('non-public address blocked')
    return host, port, infos


def _pinned_connect(infos: list[tuple], timeout: float) -> socket.socket:
    deadline = time.monotonic() + timeout
    last: OSError | None = None
    for family, sock_type, proto, _, sockaddr in infos:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        sock = socket.socket(family, sock_type, proto)
        try:
            sock.settimeout(remaining)
            sock.connect(sockaddr)
            peer = sock.getpeername()[0]
            if not _is_public(peer) or ipaddress.ip_address(peer) != ipaddress.ip_address(sockaddr[0]):
                raise ValueError('actual connection differs from validated public address')
            return sock
        except ValueError:
            sock.close()
            raise
        except OSError as exc:
            last = exc
            sock.close()
    raise OSError('public connection failed') from last


@dataclass(frozen=True)
class PublicResponse:
    status: int
    url: str
    headers: dict[str, str]
    body: bytes
    truncated: bool


def get_public(url: str, *, max_bytes: int, timeout: float = 20,
               max_redirects: int = 3) -> PublicResponse:
    """GET a public resource with bounded bytes; follow validated redirects locally."""
    deadline = time.monotonic() + timeout
    for index in range(max_redirects + 1):
        host, port, infos = resolve_public(url)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('public request time limit exceeded')
        parts = urlsplit(url)
        cls = http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection
        conn = cls(host, port=port, timeout=remaining)
        # Standard http.client still constructs Host and performs HTTPS SNI and
        # certificate verification against the hostname, but the socket itself
        # uses the exact addresses validated above (and checks the actual peer).
        conn._create_connection = lambda *_args, **_kwargs: _pinned_connect(infos, remaining)
        try:
            path = parts.path or '/'
            if parts.query:
                path += '?' + parts.query
            conn.request('GET', path, headers={
                'User-Agent': 'vsph-agent-runtime/0.1',
                'Accept-Encoding': 'identity',
                'Connection': 'close',
            })
            response = conn.getresponse()
            headers = {key.lower(): value for key, value in response.getheaders()}
            if response.status in (301, 302, 303, 307, 308) and headers.get('location'):
                if index == max_redirects:
                    raise ValueError('public redirect limit exceeded')
                url = urljoin(url, headers['location'])
                continue
            if headers.get('content-encoding', '').lower() not in ('', 'identity'):
                raise ValueError('unsupported compressed response')
            raw = response.read(max_bytes + 1)
            return PublicResponse(response.status, url, headers, raw[:max_bytes], len(raw) > max_bytes)
        finally:
            conn.close()
    raise ValueError('public redirect limit exceeded')
