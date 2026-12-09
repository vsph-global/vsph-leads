"""Render only fixed in-memory fixtures; there is deliberately no live browser mode."""
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import version
from time import monotonic
from typing import Literal, get_args
from urllib.parse import urljoin

from .network import install_network_guards

Fixture = Literal['healthy', 'overflow', 'scrollable', 'dynamic', 'broken', 'blocked', 'malicious']
BrowserTarget = Literal['https://aster.example.test/', 'https://lumen-tools.example.test/',
                        'https://cedar-instruments.example.test/']
ASTER = 'https://aster.example.test/'
LUMEN = 'https://lumen-tools.example.test/'
CEDAR = 'https://cedar-instruments.example.test/'
# Fixed tokens cross the subprocess boundary, never caller HTML or arbitrary URLs.
TARGET_TOKENS = {'aster': ASTER, 'lumen': LUMEN, 'cedar': CEDAR}
CAMPAIGN_BROWSER_FIXTURES = {LUMEN: 'broken', CEDAR: 'healthy'}


def fixture_allowed(fixture: str, target: str) -> bool:
    return ((target == ASTER and fixture in get_args(Fixture))
            or (target in CAMPAIGN_BROWSER_FIXTURES and CAMPAIGN_BROWSER_FIXTURES[target] == fixture))


def planned_paths(target: str) -> tuple[str, ...]:
    if target == CEDAR:
        return ('/', '/about', '/contact')
    if target in (ASTER, LUMEN):
        return ('/', '/services', '/contact')
    raise ValueError('Unsupported synthetic association')


def campaign_markup(fixture: Fixture, path: str, target: str) -> str:
    """Independent, fixed documents for the two approved campaign companies."""
    if not fixture_allowed(fixture, target) or path not in planned_paths(target):
        raise ValueError('Outside campaign fixture page plan')
    documents = {
        LUMEN: {
            '/': '<h1>Lumen Tools (fictional)</h1><p>Precision hand tools and repair kits.</p>'
                 '<nav><a href="/services">Tool repair services</a><a href="/contact">Sales enquiries</a></nav>',
            '/contact': '<h1>Lumen Tools sales desk</h1><p>Fictional sales enquiries.</p>',
        },
        CEDAR: {
            '/': '<h1>Cedar Instruments (fictional)</h1><p>Calibration and laboratory equipment.</p>'
                 '<nav><a href="/about">Our calibration laboratory</a><a href="/contact">Product enquiries</a></nav>',
            '/about': '<h1>Cedar Instruments calibration laboratory</h1><p>Fictional laboratory.</p>',
            '/contact': '<h1>Cedar Instruments product enquiries</h1><p>Fictional product information.</p>',
        },
    }
    if path not in documents[target]:
        raise ValueError('Unavailable recorded destination')
    return ('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="'+CSP+'">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<style>body{font:18px Arial,sans-serif;margin:0;padding:24px;box-sizing:border-box;color:#183b35}'
            'main{max-width:720px;margin:auto}nav{display:flex;gap:16px;flex-wrap:wrap}</style>'
            '</head><body><main>'+documents[target][path]+'</main></body></html>')


PROFILES = (('desktop', 1366, 768, False), ('mobile', 390, 844, True))
MAX_PNG = 2 * 1024 * 1024
MAX_REQUESTS = 16
TIMEOUT = 5000
CSP = ("default-src 'none'; script-src 'nonce-fixture'; style-src 'unsafe-inline'; "
       "connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; "
       "form-action 'none'; worker-src 'none'; img-src 'none'; font-src 'none'")


@dataclass(frozen=True)
class Capture:
    measurement: dict
    png: bytes


def markup(fixture: Fixture, path: str, target: str = ASTER) -> str:
    if not fixture_allowed(fixture, target):
        raise ValueError('Unsupported synthetic association')
    if target != ASTER:
        return campaign_markup(fixture, path, target)
    if path not in ('/', '/services', '/contact'):
        raise ValueError('Outside fixture page plan')
    if path != '/':
        return '<meta http-equiv="Content-Security-Policy" content="'+CSP+'"><h1>'+path[1:].title()+'</h1>'
    extra = {'overflow': '<div style="width:900px">Wide content</div>',
             'scrollable': '<div style="overflow-x:auto;max-width:100%"><div style="width:900px">Scrollable catalog</div></div>',
             'dynamic': '<script nonce="fixture">document.querySelector("nav").insertAdjacentHTML("beforeend", \'<a href="/contact">Contact</a>\')</script>',
             'malicious': '<script>window.hostileRan=true;for(const u of ["https://outside.invalid/","http://127.0.0.1:1/","http://[::1]:1/"]) {fetch(u).catch(()=>{});const i=new Image();i.src=u;document.body.append(i)};try{new WebSocket("ws://127.0.0.1:1/")}catch(e){}</script><iframe src="http://127.0.0.1:1/"></iframe><a href="file:///etc/passwd">Unsafe</a><a href="https://outside.invalid/">External</a>'}.get(fixture, '')
    contact = '' if fixture == 'dynamic' else '<a href="/contact">Contact</a>'
    return ('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="'+CSP+'">'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Aster Forge fixture</title>'
            '<style>body{font:18px Arial,sans-serif;margin:0;padding:24px;box-sizing:border-box;background:#fff;color:#00255a} '
            'nav{display:flex;flex-wrap:wrap;gap:16px} main{max-width:800px;margin:32px auto} '
            'a{color:#0069c8} iframe{width:100%;height:40px;border:0}</style></head><body>'
            '<main><h1>Aster Forge (fictional)</h1><p>Controlled browser fixture — not a real website.</p>'
            '<nav><a href="/services">Services</a>'+contact+'</nav>'+extra+'</main></body></html>')


def render(fixture: Fixture, target: str, executable_path: str | None = None) -> list[Capture]:
    if not fixture_allowed(fixture, target):
        raise ValueError('Unsupported synthetic association')
    from playwright.sync_api import sync_playwright
    captures = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable_path, chromium_sandbox=True,
                                    timeout=TIMEOUT, args=['--host-resolver-rules=MAP * ~NOTFOUND'])
        try:
            for name, width, height, mobile in PROFILES:
                started = monotonic()
                context = browser.new_context(viewport={'width':width,'height':height},
                    device_scale_factor=1, is_mobile=mobile, has_touch=mobile, locale='en-US',
                    timezone_id='UTC', offline=True, service_workers='block', accept_downloads=False,
                    ignore_https_errors=False, permissions=[])
                try:
                    denied = []
                    install_network_guards(context, denied, MAX_REQUESTS)
                    page = context.new_page()
                    page.set_default_timeout(TIMEOUT)
                    page.set_default_navigation_timeout(TIMEOUT)
                    page.set_content(markup(fixture,'/',target),wait_until='domcontentloaded',timeout=TIMEOUT)
                    metrics = page.evaluate('''() => {
                      const root=document.documentElement;
                      const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0};
                      return {client_width:root.clientWidth,scroll_width:root.scrollWidth,
                        inner_width:innerWidth,visual_width:Math.round(visualViewport.width),
                        viewport_meta:!!document.querySelector('meta[name="viewport"]'),
                        links:[...document.querySelectorAll('a[href]')].filter(visible).slice(0,12).map(a=>({href:a.getAttribute('href'),text:a.innerText.slice(0,100)})),
                        scrollable_containers:[...document.querySelectorAll('body *')].filter(e=>['auto','scroll'].includes(getComputedStyle(e).overflowX)&&e.scrollWidth>e.clientWidth).length,
                        resource_entries:performance.getEntriesByType('resource').length,hostile_script_executed:window.hostileRan===true};
                    }''')
                    png = page.screenshot(full_page=False, animations='disabled', timeout=TIMEOUT)
                    if not png.startswith(b'\x89PNG\r\n\x1a\n') or len(png)>MAX_PNG:
                        raise ValueError('Capture outside PNG bounds')
                    timestamp = datetime.now(timezone.utc).isoformat()
                    sampled = []
                    for link in metrics.pop('links'):
                        url = urljoin(target,link['href'])
                        if url not in tuple(urljoin(target, path) for path in planned_paths(target) if path != '/'):
                            sampled.append({'url':url,'status':'not_run','reason':'Outside fixed fixture page plan'})
                            continue
                        if len([x for x in sampled if x['status']!='not_run'])>=2:
                            break
                        if fixture in ('broken','blocked') and url==target+'services':
                            sampled.append({'url':url,'status':'finding' if fixture=='broken' else 'blocked',
                                'reason':'Recorded fixture destination 404' if fixture=='broken' else 'Recorded fixture destination 403'})
                            continue
                        page.set_content(markup(fixture,'/'+url.rsplit('/',1)[1],target),wait_until='domcontentloaded',timeout=TIMEOUT)
                        heading = page.locator('h1').inner_text(timeout=TIMEOUT)
                        sampled.append({'url':url,'status':'pass','reason':'Controlled destination document rendered: '+heading})
                    if len(denied)>MAX_REQUESTS or len(context.pages)!=1:
                        raise ValueError('Fixture request/page budget exceeded')
                    captures.append(Capture({'viewport':name,'width':width,'height':height,'mobile_emulation':mobile,
                        'browser_version':browser.version,'playwright_version':version('playwright'),
                        'captured_at':timestamp,'source_url':target,'elapsed_ms':round((monotonic()-started)*1000),
                        'denied_requests':len(denied),'sampled_navigation':sampled,
                        'enquiry_visible':any(x['url']==target+'contact' for x in sampled),**metrics},png))
                finally:
                    context.close()
        finally:
            browser.close()
    return captures
