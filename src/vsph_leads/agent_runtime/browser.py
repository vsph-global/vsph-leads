"""browser_open tool: bounded Playwright headless page open (Phase 4)."""
from datetime import datetime, timezone
import time
import os
import http.client
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult
from .fetch import MAX_TEXT, validate_public_url
from .net import get_public
from .runtime import Tool


class BrowserArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str = Field(min_length=8, max_length=2048)


class PageBrowser:
    """Opens one public page in headless Chromium; no login, forms or CAPTCHA bypass."""

    def __init__(self, open_page=None, timeout_ms: int = 30000):
        self._open_page = open_page or self._playwright_open
        self.timeout_ms = timeout_ms

    def _playwright_open(self, url: str) -> dict:
        from playwright.sync_api import sync_playwright

        # The browser must not make its own network connection. Relay only
        # bounded public GETs through the DNS/peer-validated transport; deny
        # all other requests including WebSocket and service-worker traffic.
        deadline = time.monotonic() + self.timeout_ms / 1000
        max_requests, max_resource_bytes, max_page_bytes = 32, 1_000_000, 6_000_000
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or None, args=[
                '--disable-quic', '--disable-background-networking',
                '--force-webrtc-ip-handling-policy=disable_non_proxied_udp',
                '--host-resolver-rules=MAP * ~NOTFOUND',
            ])
            try:
                context = browser.new_context(
                    viewport={'width': 1280, 'height': 800}, service_workers='block',
                    accept_downloads=False,
                )
                context.set_offline(True)
                context.route_web_socket('**/*', lambda socket: socket.close())
                page = context.new_page()
                used_requests = used_bytes = 0
                document_url, document_status = url, 0

                def relay(route):
                    nonlocal used_requests, used_bytes, document_url, document_status
                    req = route.request
                    remaining = deadline - time.monotonic()
                    allowance = min(max_resource_bytes, max_page_bytes - used_bytes)
                    if (
                        req.method != 'GET'
                        or req.resource_type not in ('document', 'stylesheet', 'script', 'xhr', 'fetch')
                        or used_requests >= max_requests or allowance <= 0 or remaining <= 0
                    ):
                        route.abort()
                        return
                    used_requests += 1
                    try:
                        reply = get_public(req.url, max_bytes=allowance, timeout=min(remaining, 12))
                        used_bytes += len(reply.body)
                        if reply.truncated:
                            route.abort()
                            return
                        headers = {key: val for key, val in reply.headers.items()
                                   if key in ('content-type', 'content-security-policy', 'access-control-allow-origin')}
                        if req.resource_type == 'document' and req.frame == page.main_frame:
                            document_url, document_status = reply.url, reply.status
                        route.fulfill(status=reply.status, headers=headers, body=reply.body)
                    except (ValueError, OSError, http.client.HTTPException):
                        route.abort()

                context.route('**/*', relay)
                page.goto(url, wait_until='domcontentloaded', timeout=self.timeout_ms)
                remaining_ms = max(1, min(5000, int((deadline - time.monotonic()) * 1000)))
                body = page.locator('body').inner_text(timeout=remaining_ms) if page.locator('body').count() else ''
                return {
                    'url': document_url,
                    'status': document_status,
                    'title': page.title()[:200],
                    'text': ' '.join(body.split())[:MAX_TEXT],
                }
            finally:
                browser.close()

    def open(self, url: str) -> dict:
        validate_public_url(url)
        return self._open_page(url)


def browser_tool(browser: PageBrowser) -> Tool:
    def handler(args: BrowserArgs) -> ToolResult:
        try:
            page = browser.open(args.url)
        except ValueError as exc:
            return ToolResult(status='denied', error=str(exc))
        now = datetime.now(timezone.utc)
        evidence = [Evidence(
            id=uuid4().hex, tool='browser_open', source_url=page['url'], excerpt=page['text'],
            observed_at=now, payload={'title': page['title'], 'status': page['status']},
        )] if page.get('status') == 200 else []
        return ToolResult(data=page, evidence=evidence)

    return Tool(
        'browser_open',
        'Open one public page in a headless browser and return rendered title and text.',
        BrowserArgs, handler,
    )
