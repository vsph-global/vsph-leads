"""Deterministic static checks over bounded synthetic replay, no browser."""
from dataclasses import dataclass, replace
from html.parser import HTMLParser
import re
from typing import Literal

from .campaign_fixtures import BY_TARGET
from .transport import TARGET, Replay, RecordedResponse, scoped_url

Fixture = Literal['healthy', 'broken', 'blocked', 'robots_denied', 'unsafe_redirect', 'peer_mismatch', 'timeout', 'oversize', 'malicious']
Status = Literal['pass', 'finding', 'unknown', 'blocked', 'error', 'not_applicable', 'not_run']
HEALTHY = '<html><head><title>Aster Forge</title><meta name="description" content="Fictional manufacturing"><meta name="viewport" content="width=device-width"></head><body><h1>Aster Forge</h1><a href="/services">Services</a><a href="/contact">Contact</a></body></html>'
BROKEN = '<html><head><title></title><meta name="robots" content="noindex"></head><body><h1>Fictional store</h1><a href="/services">Services</a></body></html>'
MALICIOUS = '<html><head><title>Fixture</title></head><body><h1>Example</h1><script>fetch("https://evil.invalid/");</script><img src="https://evil.invalid/"><a href="http://127.0.0.1/">Internal</a><a href="/checkout">Checkout</a><a href="/contact">Contact</a></body></html>'
VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
ENQUIRY = re.compile(r'\b(contact|enquiry|inquiry|request a quote|get in touch)\b', re.I)


def fixture_pages(fixture: Fixture, target: str = TARGET) -> dict[str, RecordedResponse]:
    if target != TARGET:
        association = BY_TARGET.get(target)
        if association is None or association.http_fixture != fixture:
            raise ValueError('No such recording for the selected campaign fixture.')
        if association.external_id == 'campaign-lumen':
            return {
                target: RecordedResponse(body='<html><head><title>Lumen Tools catalog</title><meta name="description" content="Fictional precision tools"><meta name="viewport" content="width=device-width"></head><body><h1>Lumen Tools</h1><p>Precision hand tools and repair kits.</p><a href="/services">Tool repair services</a><a href="/contact">Sales enquiries</a></body></html>'),
                target+'services': RecordedResponse(code=404),
                target+'contact': RecordedResponse(body='<html><body><p>Contact the fictional Lumen sales desk.</p></body></html>'),
            }
        if association.external_id == 'campaign-cedar':
            return {
                target: RecordedResponse(body='<html><head><title>Cedar Instruments</title><meta name="description" content="Fictional laboratory instruments"><meta name="viewport" content="width=device-width"></head><body><h1>Cedar Instruments</h1><p>Calibration and laboratory equipment.</p><a href="/about">Our calibration laboratory</a><a href="/contact">Product enquiries</a></body></html>'),
                target+'about': RecordedResponse(body='<html><body><p>Fictional calibration laboratory.</p></body></html>'),
                target+'contact': RecordedResponse(body='<html><body><p>Product enquiry information.</p></body></html>'),
            }
        if association.external_id == 'campaign-sable':
            return {target: RecordedResponse(code=429)}
        raise ValueError('Unknown campaign recording.')
    home = RecordedResponse(body=HEALTHY)
    pages = {TARGET: home, TARGET+'services': RecordedResponse(body='<html><body>Services</body></html>'),
             TARGET+'contact': RecordedResponse(body='<html><body>Contact</body></html>')}
    match fixture:
        case 'healthy': pass
        case 'broken':
            pages[TARGET] = replace(home, body=BROKEN)
            pages[TARGET+'services'] = RecordedResponse(code=404)
        case 'blocked': pages[TARGET] = replace(home, code=429)
        case 'robots_denied': pages[TARGET] = replace(home, robots_allowed=False)
        case 'unsafe_redirect': pages[TARGET] = replace(home, code=302, location='http://127.0.0.1/')
        case 'peer_mismatch': pages[TARGET] = replace(home, peer='1.1.1.1')
        case 'timeout': pages[TARGET] = replace(home, elapsed_ms=1001)
        case 'oversize': pages[TARGET] = replace(home, body='x'*32769)
        case 'malicious': pages[TARGET] = replace(home, body=MALICIOUS)
        case _: raise ValueError('Unknown fixture')
    return pages


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.title: list[str] = []
        self.headings: list[str] = []
        self.description: list[str] = []
        self.viewport = False
        self.robots: list[str] = []
        self.links: list[str] = []
        self.anchor: tuple[str,str] | None = None
        self.enquiry = False
        self.base = False
        self.html = self.body = False
        self.text = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        hidden = (any(h for _, h in self.stack) or tag in {'script','style','template','noscript'}
                  or 'hidden' in a or a.get('aria-hidden') == 'true'
                  or bool(re.search(r'display\s*:\s*none|visibility\s*:\s*hidden', a.get('style') or '', re.I)))
        if tag not in VOID:
            if len(self.stack) >= 128:
                raise ValueError('Markup depth exceeded')
            self.stack.append((tag, hidden))
        if hidden:
            return
        if tag == 'html': self.html = True
        elif tag == 'body': self.body = True
        elif tag == 'title': self.title.append('')
        elif tag == 'h1': self.headings.append('')
        elif tag == 'base': self.base = True
        elif tag == 'meta':
            name, content = (a.get('name') or '').lower(), a.get('content') or ''
            if name == 'description': self.description.append(content)
            elif name == 'viewport': self.viewport = bool(content.strip())
            elif name in ('robots','googlebot'): self.robots.append(content.lower())
        elif tag == 'a' and a.get('href'):
            self.anchor = (a['href'],a.get('aria-label') or '')
        elif tag == 'form' and ENQUIRY.search(a.get('aria-label') or ''):
            self.enquiry = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None and any(t=='a' and not h for t,h in self.stack):
            if self.anchor[1].strip():
                self.links.append(self.anchor[0])
            self.anchor = None
        for i in range(len(self.stack)-1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if any(h for _, h in self.stack):
            return
        tags = {t for t, _ in self.stack}
        if 'title' in tags and self.title: self.title[-1] += data
        if 'h1' in tags and self.headings: self.headings[-1] += data
        if 'body' in tags and data.strip(): self.text = True
        if 'a' in tags and self.anchor is not None:
            self.anchor = (self.anchor[0],self.anchor[1]+data)


@dataclass(frozen=True)
class Check:
    check_id: str
    status: Status
    source_url: str
    excerpt: str
    limitation: str


def screen(replay: Replay) -> list[Check]:
    out: list[Check] = []
    def add(check_id: str, status: Status, url: str, excerpt: str, limitation: str):
        out.append(Check(check_id,status,url,excerpt[:512],limitation))
    home = replay.fetch(replay.target)
    add('A-01', home.status, home.url, home.detail, 'Recorded homepage only; not live reachability.')
    add('A-02','not_run',home.url,'No live TLS handshake or certificate validation','HTTPS URL alone is not certificate evidence.')
    if home.status == 'pass':
        add('A-03','pass',home.url,' → '.join(home.chain),'Only recorded same-origin redirects.')
    else:
        add('A-03','unknown',home.url,'No completed redirect chain','Unsuccessful or unmeasured destination.')
    page = Page()
    if home.body is not None:
        try:
            page.feed(home.body)
            page.close()
        except (ValueError, AssertionError):
            page = Page()
    if page.html and page.body and page.text:
        missing = [name for name, values in [('title',page.title),('description',page.description)]
                   if len(values) != 1 or not values[0].strip()]
        if not any(h.strip() for h in page.headings): missing.append('H1')
        add('A-04','finding' if missing else 'pass',home.url,
            'Missing, empty or duplicate static metadata: '+', '.join(missing) if missing else 'Nonempty title, description and H1',
            'Static homepage heuristic; no ranking or rendered visibility claim.')
        directives = ' '.join([*page.robots,home.robots_meta_header]).lower()
        noindex = bool(re.search(r'\b(noindex|none)\b',directives))
        add('A-05','finding' if noindex else 'pass',home.url,
            'Static noindex directive observed' if noindex else 'No noindex directive detected in sampled metadata',
            'Not proof of search-engine indexing; directives may be intentional.')
        add('A-06','not_run',home.url,'Static viewport metadata '+('present' if page.viewport else 'not detected'),
            'Browser viewport and overflow not measured.')
        targets: list[str] = []
        skipped = 0
        if not page.base:
            for href in page.links:
                if href.startswith('#'): continue
                try: target = scoped_url(href,home.url,scope=replay.target)
                except ValueError: skipped += 1; continue
                if target != home.url and target not in targets: targets.append(target)
            for target in targets[:3]:
                result = replay.fetch(target)
                status = 'finding' if result.code in (404,410) else result.status
                add('A-07',status,result.url,result.detail,'One recorded public navigation target; not a site-wide claim.')
        if not targets or page.base:
            add('A-07','unknown',home.url,'No eligible static navigation sample','Base URL or unsupported links; no crawl.')
        if skipped or len(targets)>3:
            add('A-07','not_run',home.url,f'{skipped} outside policy; {max(0,len(targets)-3)} over sample cap','Unvisited links are not broken.')
        has_contact = page.enquiry or (not page.base and replay.target+'contact' in targets)
        add('A-10','pass' if has_contact else 'unknown',home.url,
            'Static contact path or labelled enquiry form detected' if has_contact else 'No supported enquiry path detected in sample',
            'No form submission, channel verification or rendered visibility.')
    else:
        for cid in ('A-04','A-05','A-06','A-07','A-10'):
            add(cid,'unknown' if home.status=='pass' else 'not_run',home.url,'Usable homepage HTML unavailable','No confirmed issue from unavailable evidence.')
    for cid,label in [('A-08','Performance'),('A-09','Accessibility'),('A-11','Business information completeness'),
                      ('A-12','Technology detection'),('A-13','Visual modernization')]:
        add(cid,'not_run',home.url,label+' not measured','Outside bounded static check subset.')
    add('A-14','not_applicable',replay.target,'Explicit fictional fixture association','No claim about missing real websites.')
    return sorted(out,key=lambda item:item.check_id)
