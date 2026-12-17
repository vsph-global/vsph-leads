"""browser_open tool: bounded Playwright headless page open (Phase 4)."""
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .contracts import Evidence, ToolResult
from .fetch import MAX_TEXT, validate_public_url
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

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={'width': 1280, 'height': 800})
                response = page.goto(url, wait_until='domcontentloaded', timeout=self.timeout_ms)
                body = page.locator('body').inner_text(timeout=5000) if page.locator('body').count() else ''
                return {
                    'url': page.url,
                    'status': response.status if response else 0,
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
            id=uuid4().hex, tool='browser_open', source_url=page['url'], excerpt=page['text'][:500],
            observed_at=now, payload={'title': page['title'], 'status': page['status']},
        )] if page.get('status') == 200 else []
        return ToolResult(data=page, evidence=evidence)

    return Tool(
        'browser_open',
        'Open one public page in a headless browser and return rendered title and text.',
        BrowserArgs, handler,
    )
