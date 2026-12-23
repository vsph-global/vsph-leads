"""The local live runtime does not rely on an operator egress-attestation flag."""
import socket

import pytest

from vsph_leads.agent_runtime import net
from vsph_leads.agent_runtime.browser import PageBrowser


def address(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', (ip, 80))]


@pytest.mark.parametrize('ip', ['127.0.0.1', '192.168.1.2', '224.1.2.3', '169.254.169.254'])
def test_public_get_denies_special_and_private_resolution(monkeypatch, ip):
    monkeypatch.setattr(net.socket, 'getaddrinfo', lambda *_a, **_kw: address(ip))
    monkeypatch.setattr(net.socket, 'socket', lambda *_a: pytest.fail('private connection attempted'))
    with pytest.raises(ValueError, match='non-public'):
        net.get_public('http://example.net/', max_bytes=8)


def test_public_get_pins_endpoint_and_revalidates_redirect(monkeypatch):
    resolved, connected = [], []

    def resolve(host, *_a, **_kw):
        resolved.append(host)
        return address('8.8.8.8' if host == 'example.net' else '127.0.0.1')

    class Socket:
        def settimeout(self, _v): pass
        def connect(self, addr): connected.append(addr)
        def getpeername(self): return connected[-1]
        def close(self): pass

    class Response:
        status = 302

        def getheaders(self): return [('Location', 'http://private.example/secret')]

    class Connection:
        def __init__(self, *_a, **_kw): self.sock = None
        def request(self, *_a, **_kw): self.sock = self._create_connection()
        def getresponse(self): return Response()
        def close(self):
            if self.sock: self.sock.close()

    monkeypatch.setattr(net.socket, 'getaddrinfo', resolve)
    monkeypatch.setattr(net.socket, 'socket', lambda *_a: Socket())
    monkeypatch.setattr(net.http.client, 'HTTPConnection', Connection)
    with pytest.raises(ValueError, match='non-public'):
        net.get_public('http://example.net/', max_bytes=10)
    assert resolved == ['example.net', 'private.example']
    assert connected == [('8.8.8.8', 80)]


def test_pinned_connect_checks_actual_peer(monkeypatch):
    class Socket:
        def settimeout(self, _v): pass
        def connect(self, _addr): pass
        def getpeername(self): return ('127.0.0.1', 80)
        def close(self): pass

    monkeypatch.setattr(net.socket, 'socket', lambda *_a: Socket())
    with pytest.raises(ValueError, match='actual connection'):
        net._pinned_connect(address('8.8.8.8'), 1)


def test_real_browser_relay_blocks_private_and_non_read_only_requests(monkeypatch):
    import os
    # Production code defaults to Playwright's installed Chromium. Tests may
    # explicitly supply a local executable, as in the rest of the repo.
    if not os.environ.get('CHROMIUM_PATH'):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            if not os.path.isfile(p.chromium.executable_path):
                pytest.skip('Chromium not installed')
    transmitted = []
    observed = []
    html = b'''<!doctype html><title>Business site</title><body><p id="result">Visible public text</p>
    <script src="/site.js"></script><script src="http://127.0.0.1/private"></script><script>
    fetch("http://127.0.0.1/private").catch(()=>{});
    fetch("/write",{method:"POST",body:"hi"}).catch(()=>{});
    </script></body>'''

    monkeypatch.setattr('vsph_leads.agent_runtime.browser.validate_public_url', lambda _url: None)

    def get(url, **_kw):
        observed.append(url)
        if url.startswith('http://127.0.0.1'):
            raise ValueError('non-public address blocked')
        transmitted.append(url)
        if url.endswith('/site.js'):
            return net.PublicResponse(200, url, {'content-type': 'text/javascript'},
                b'document.getElementById("result").textContent = "Rendered public text";', False)
        return net.PublicResponse(200, url, {'content-type': 'text/html'}, html, False)

    monkeypatch.setattr('vsph_leads.agent_runtime.browser.get_public', get)
    page = PageBrowser(timeout_ms=6000).open('http://example.net/')
    assert page['title'] == 'Business site'
    assert page['status'] == 200
    assert 'Rendered public text' in page['text']
    assert transmitted == ['http://example.net/', 'http://example.net/site.js']
    assert 'http://127.0.0.1/private' in observed
    assert not any(url.endswith('/write') for url in observed)


def test_browser_redirect_preserves_final_document_relative_urls(monkeypatch):
    import os
    if not os.environ.get('CHROMIUM_PATH'):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            if not os.path.isfile(p.chromium.executable_path):
                pytest.skip('Chromium not installed')
    old = 'http://example.net/'
    final = 'https://www.example.net/about/'
    transmitted = []

    def get(url, **_kw):
        transmitted.append(url)
        if url == old:
            return net.PublicResponse(200, final, {'content-type':'text/html'},
                b'<title>Business site</title><body><p id="name">Placeholder</p><script src="relative.js"></script></body>', False)
        if url == final+'relative.js':
            return net.PublicResponse(200, url, {'content-type':'text/javascript'},
                b'document.getElementById("name").textContent = "Actual business";', False)
        raise AssertionError('Unexpected request '+url)

    monkeypatch.setattr('vsph_leads.agent_runtime.browser.validate_public_url', lambda _url: None)
    monkeypatch.setattr('vsph_leads.agent_runtime.browser.get_public', get)
    page = PageBrowser(timeout_ms=6000).open(old)
    assert page['url'] == final
    assert 'Actual business' in page['text']
    assert transmitted == [old, final+'relative.js']
