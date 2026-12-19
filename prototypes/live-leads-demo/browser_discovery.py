"""Bounded demo discovery from OSM, with offline Chromium document inspection.

No direct browser internet egress. No Google/social scraping. Only public HTTP(S)
documents fetched through a pinned-IP, TLS-verified transport; scripts disabled.
"""
import http.client
import ipaddress
import json
import math
import re
import socket
import ssl
import time
import urllib.robotparser
from urllib.parse import urlsplit, urlunsplit, urljoin, urlencode

USER_AGENT = "VSPHLeadDemo/0.1 (+https://github.com/vsph-global/vsph-leads)"
OVERPASS = "https://overpass.private.coffee/api/interpreter"
# Approximate city centres for demo queries; not administrative boundaries.
CITY_CENTRES = {"mumbai": (19.0760, 72.8777), "lucknow": (26.8467, 80.9462),
                "gorakhpur": (26.7606, 83.3732), "delhi": (28.6139, 77.2090),
                "bengaluru": (12.9716, 77.5946), "bangalore": (12.9716, 77.5946),
                "noida": (28.5355, 77.3910)}
_retry_after = 0.0
MAX_BODY = 512_000
MAX_SITES = 4
SMALL_HOTEL_MAX_ROOMS = 50
CATEGORIES = {
    "dentist": ("dentist", "dental clinics", "dental clinic", "dentists"),
    "clinic": ("clinics", "clinic", "medical clinics"),
    "hospital": ("hospital", "hospitals"),
    "restaurant": ("restaurant", "restaurants"),
    "cafe": ("cafe", "cafes", "coffee shops"),
    "hotel": ("hotel", "hotels"),
    "fitness": ("gym", "gyms", "fitness centres", "fitness centers"),
    "software": ("software companies", "software company", "it companies", "software firms"),
    "lawyer": ("lawyers", "law firms", "lawyer"),
    "pharmacy": ("pharmacy", "pharmacies", "medical stores"),
    "beauty": ("salons", "salon", "beauty salons"),
    "bakery": ("bakery", "bakeries"),
}
TAGS = {
    "dentist": (("amenity", "dentist"), ("healthcare", "dentist")),
    "clinic": (("amenity", "clinic"), ("healthcare", "clinic")),
    "hospital": (("amenity", "hospital"), ("healthcare", "hospital")),
    "restaurant": (("amenity", "restaurant"),),
    "cafe": (("amenity", "cafe"),),
    "hotel": (("tourism", "hotel"),),
    "fitness": (("leisure", "fitness_centre"),),
    "software": (("office", "it"),),
    "lawyer": (("office", "lawyer"),),
    "pharmacy": (("amenity", "pharmacy"),),
    "beauty": (("shop", "beauty"), ("shop", "hairdresser")),
    "bakery": (("shop", "bakery"),),
}
BLOCKED_DOMAINS = ("google.com", "google.co.in", "linkedin.com", "instagram.com",
                   "facebook.com", "fb.com", "twitter.com", "x.com", "youtube.com",
                   "maps.app.goo.gl", "goo.gl", "wa.me", "whatsapp.com")


class DiscoveryError(Exception):
    pass


class SourceUnavailable(DiscoveryError):
    pass


def parse_query(query):
    query = " ".join(query.split())
    match = re.fullmatch(r"\s*(.+?)\s+in\s+(.+?)\s*", query, flags=re.I)
    if not match:
        raise DiscoveryError("Use a business category and Indian city, e.g. dental clinics in Lucknow.")
    category, city = match.groups()
    category = re.sub(r"^(find me|find|search for|show me|list)\s+", "", category.strip(), flags=re.I).casefold()
    small = bool(re.match(r"^(small-sized|small-scale|small)\s+", category))
    if small:
        category = re.sub(r"^(small-sized|small-scale|small)\s+", "", category)
    kind = next((key for key, names in CATEGORIES.items() if category in names), None)
    if kind is None:
        raise DiscoveryError("Try dental clinics, hospitals, restaurants, cafes, hotels, gyms, software companies, law firms, pharmacies, salons or bakeries.")
    if not 2 <= len(city) <= 60 or not all(ch.isalpha() or ch in " '-" for ch in city):
        raise DiscoveryError("Enter a single Indian city name.")
    return kind, city, small


def public_ips(host, port):
    addresses = {ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not addresses or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in addresses):
        raise DiscoveryError("Non-public network destination blocked.")
    return sorted(map(str, addresses))


def safe_parts(url, website=False):
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or len(url) > 2048:
        raise DiscoveryError("Invalid public website URL.")
    if p.port not in (None, 80 if p.scheme == "http" else 443):
        raise DiscoveryError("Nonstandard port blocked.")
    host = p.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    if website and any(host == domain or host.endswith("." + domain) for domain in BLOCKED_DOMAINS):
        raise DiscoveryError("Platform website inspection is disabled.")
    return p, host


def request_document(url, *, website=False, data=None, max_bytes=MAX_BODY, timeout=7):
    """Resolve public DNS once, connect to that IP, verify TLS for the original host.
    Do not follow redirects or use proxy environment variables.
    """
    p, host = safe_parts(url, website)
    port = 443 if p.scheme == "https" else 80
    addresses = public_ips(host, port)
    ip = addresses[0]
    sock = socket.create_connection((ip, port), timeout=timeout)
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        if p.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        conn.sock = sock
        target = urlunsplit(("", "", p.path or "/", p.query, ""))
        headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Connection": "close"}
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        conn.request("POST" if data is not None else "GET", target, body=data, headers=headers)
        response = conn.getresponse()
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise DiscoveryError("Unexpected encoded response.")
        if int(response.getheader("Content-Length") or "0") > max_bytes:
            raise DiscoveryError("Response exceeds demo size limit.")
        deadline = time.monotonic() + timeout
        chunks, size = [], 0
        while size <= max_bytes:
            if time.monotonic() > deadline:
                raise DiscoveryError("Response exceeded time limit.")
            chunk = response.read1(min(65536, max_bytes + 1 - size))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        if size > max_bytes:
            raise DiscoveryError("Response exceeds demo size limit.")
        return response.status, response.getheader("Content-Type", ""), b"".join(chunks)
    finally:
        conn.close()
        sock.close()


def overpass_query(kind, city):
    # Only locally enumerated tag values and restricted city characters are interpolated.
    # Exact case-insensitive settlement match in India; radius, not administrative boundary.
    if kind not in TAGS or not 2 <= len(city) <= 60 or not all(ch.isalpha() or ch in " '-" for ch in city):
        raise DiscoveryError("Unsupported query.")
    centre = CITY_CENTRES.get(city.casefold())
    if centre:
        lat, lon = centre
        # An indexed bounding-box query avoids computing distance to every geometry.
        dlat = 8 / 111.32
        dlon = 8 / (111.32 * math.cos(math.radians(lat)))
        bbox = ",".join(f"{n:.5f}" for n in (lat - dlat, lon - dlon, lat + dlat, lon + dlon))
        filters = "".join(f'nwr["{key}"="{value}"]["name"]({bbox});' for key, value in TAGS[kind])
        return f"[out:json][timeout:25];({filters});out tags 50;"
    filters = "".join(f'nwr(around.centres:12000)["{key}"="{value}"]["name"];' for key, value in TAGS[kind])
    return ('[out:json][timeout:25];'
            'area["ISO3166-1"="IN"]["admin_level"="2"]->.country;'
            f'node(area.country)["place"~"^(city|town)$"]["name"~"^{city}$",i]->.centres;'
            '.centres out tags 5;'
            f'({filters});out tags 50;')


def field(value, url, quote):
    return {"value": value, "url": url, "quote": quote}


def role_email(value):
    return bool(re.fullmatch(r"(?:info|contact|hello|office|sales|support|enquiry|enquiries|inquiry|inquiries|reception|appointments|booking|admin|business|care|clinic)@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", value, re.I))


def valid_phone(value):
    return bool(re.fullmatch(r"[+\d()\s.-]{7,30}", value)) and 7 <= len(re.sub(r"\D", "", value)) <= 15


def profile_link(value, platform):
    try:
        p = urlsplit(value)
        host = (p.hostname or "").lower()
        if p.scheme not in ("http", "https") or p.username or p.password:
            return False
        if platform == "linkedin":
            return (host == "linkedin.com" or host.endswith(".linkedin.com")) and p.path.startswith(("/in/", "/company/"))
        return (host == "instagram.com" or host.endswith(".instagram.com")) and bool(p.path.strip("/")) and not p.path.startswith(("/p/", "/reel/", "/stories/"))
    except ValueError:
        return False


def osm_results(payload, city, kind=None, small=False):
    elements = payload.get("elements")
    if not isinstance(elements, list) or payload.get("remark"):
        raise DiscoveryError("OpenStreetMap returned an incomplete query. Try again later.")
    centres = [e for e in elements if isinstance(e, dict) and e.get("tags", {}).get("place") in ("city", "town")]
    if city.casefold() not in CITY_CENTRES and len(centres) != 1:
        raise DiscoveryError("City not found or ambiguous in OpenStreetMap. Try another city.")
    records, seen = [], set()
    for e in elements:
        if not isinstance(e, dict) or e in centres:
            continue
        tags = e.get("tags", {})
        name, element_type, oid = tags.get("name"), e.get("type"), e.get("id")
        if not isinstance(name, str) or not name.strip() or len(name) > 250 or element_type not in ("node", "way", "relation") or not isinstance(oid, int):
            continue
        identity = (element_type, oid)
        if identity in seen:
            continue
        seen.add(identity)
        url = f"https://www.openstreetmap.org/{element_type}/{oid}"
        item = dict.fromkeys(("location", "website", "phone", "email", "person", "role", "linkedin", "instagram"))
        item["name"] = field(name, url, f"name={name}")
        if small and kind == "hotel":
            # Size is a demo preference, not a universal definition of a small hotel.
            counts = [(key, tags[key]) for key in ("rooms", "capacity:rooms") if key in tags]
            valid = [(key, int(value)) for key, value in counts if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value) and int(value) > 0]
            item["room_count"] = None
            if valid and len(valid) == len(counts) and len({count for _, count in valid}) == 1:
                key, count = valid[0]
                if count > SMALL_HOTEL_MAX_ROOMS:
                    continue
                item["room_count"] = field(str(count), url, f"{key}={count}")
        address = ", ".join(str(tags[k]) for k in ("addr:housenumber", "addr:street", "addr:suburb", "addr:city", "addr:postcode") if tags.get(k))
        if address:
            item["location"] = field(address, url, address)
        for key, keys in {"website": ("website", "contact:website"), "phone": ("contact:phone", "phone"),
                          "email": ("contact:email", "email"), "linkedin": ("contact:linkedin",), "instagram": ("contact:instagram",)}.items():
            for tag in keys:
                value = tags.get(tag)
                if not isinstance(value, str) or not value or len(value) > 300:
                    continue
                value = value.strip()
                if key == "website":
                    try:
                        safe_parts(value, True)
                    except (DiscoveryError, ValueError):
                        continue
                if key == "phone" and not valid_phone(value):
                    continue
                if key == "email" and not role_email(value):
                    continue
                if key in ("linkedin", "instagram") and not profile_link(value, key):
                    continue
                item[key] = field(value, url, f"{tag}={value}")
                break
        records.append(item)
    # Prefer records with actual websites for the demonstration; this is not a fit score.
    records.sort(key=lambda x: (small and kind == "hotel" and not bool(x.get("room_count")), not bool(x["website"]), x["name"]["value"].casefold()))
    return records[:10]


def response_payload(status, ctype, raw):
    # Keep provider text out of the UI; bounded repr in local console preserves diagnostics.
    print(f"[discovery] Overpass HTTP {status}; content-type={str(ctype)[:100]!r}; bytes={len(raw)}", flush=True)
    if status != 200:
        raise SourceUnavailable(f"Business source returned HTTP {status}.")
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise SourceUnavailable("Business source returned non-JSON or malformed JSON.") from exc
    if not isinstance(payload, dict):
        raise SourceUnavailable("Business source returned an unexpected JSON structure.")
    remark = payload.get("remark")
    if remark:
        message = str(remark)[:600]
        print(f"[discovery] Overpass remark: {message!r}", flush=True)
        lowered = message.casefold()
        if "memory" in lowered or "maxsize" in lowered:
            raise SourceUnavailable("Business source exceeded its query memory limit.")
        if "timed out" in lowered or "timeout" in lowered or "time limit" in lowered:
            raise SourceUnavailable("Business source timed out.")
        raise SourceUnavailable("Business source reported a query error; see the server terminal.")
    if not isinstance(payload.get("elements"), list):
        print(f"[discovery] Unexpected JSON keys: {list(payload)[:15]!r}", flush=True)
        raise SourceUnavailable("Business source returned JSON without a result list.")
    return payload


def discover(query):
    global _retry_after
    kind, city, small = parse_query(query)
    if time.monotonic() < _retry_after:
        raise SourceUnavailable("Business source is cooling down after a failed request. Wait at least 30 seconds before retrying.")
    body = urlencode({"data": overpass_query(kind, city)}).encode()
    try:
        status, ctype, raw = request_document(OVERPASS, data=body, max_bytes=1_500_000, timeout=40)
    except (OSError, http.client.HTTPException, DiscoveryError) as exc:
        _retry_after = time.monotonic() + 30
        raise SourceUnavailable("Business source unavailable. Wait at least 30 seconds before retrying.") from exc
    try:
        payload = response_payload(status, ctype, raw)
    except SourceUnavailable as exc:
        _retry_after = time.monotonic() + 30
        raise SourceUnavailable(str(exc) + " Wait at least 30 seconds before retrying.") from exc
    return osm_results(payload, city, kind, small), city, small, kind


def allowed_robots(url):
    p, _ = safe_parts(url, True)
    robots = urlunsplit((p.scheme, p.netloc, "/robots.txt", "", ""))
    status, _, body = request_document(robots, website=True, max_bytes=128_000)
    if status in (404, 410):
        return True
    if status != 200:
        return False
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(body.decode("utf-8", "replace").splitlines())
    # The prototype skips sites that ask for a crawl delay; no automatic retries.
    return parser.can_fetch(USER_AGENT, url) and not parser.crawl_delay(USER_AGENT) and not parser.request_rate(USER_AGENT)


def extract_page(page, url):
    if not allowed_robots(url):
        return None
    status, ctype, body = request_document(url, website=True)
    if status != 200 or "text/html" not in ctype.lower():
        return None
    # Render a bounded static snapshot with zero external browser requests.
    # No login, JS, cookies, iframes, remote assets or active page navigation.
    page.set_content(body.decode("utf-8", "replace"), wait_until="domcontentloaded", timeout=5000)
    text = page.locator("body").inner_text(timeout=5000)[:18000]
    links = page.locator("a[href]").evaluate_all("(links) => links.slice(0,300).map(a => ({href:a.getAttribute('href'), text:a.innerText.slice(0,120)}))")
    return text, links


def enrich(records):
    """Inspect homepages of at most four listed businesses. Return public web sources
    for optional extraction. Static snapshots intentionally do not execute site JS.
    """
    from playwright.sync_api import sync_playwright, Error as BrowserError
    sources, inspected, skipped = {}, 0, 0
    seen_hosts = set()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, chromium_sandbox=True,
                                    args=["--disable-background-networking", "--disable-sync"])
        context = browser.new_context(java_script_enabled=False, service_workers="block", accept_downloads=False,
                                      offline=True)
        context.route("**/*", lambda route: route.abort())
        try:
            page = context.new_page()
            for row in records:
                if inspected + skipped >= MAX_SITES:
                    break
                if not row["website"]:
                    continue
                url = row["website"]["value"]
                try:
                    _, host = safe_parts(url, True)
                    if host in seen_hosts:
                        continue
                    seen_hosts.add(host)
                    result = extract_page(page, url)
                    if not result:
                        skipped += 1
                        continue
                    text, links = result
                    # Name corroboration prevents linking contacts from an unrelated website.
                    if " ".join(row["name"]["value"].casefold().split()) not in " ".join(text.casefold().split()):
                        skipped += 1
                        continue
                    inspected += 1
                    snippets = [text]
                    for anchor in links:
                        href = str(anchor.get("href") or "")
                        label = str(anchor.get("text") or "")
                        if href.startswith("mailto:"):
                            val = href[7:].split("?", 1)[0]
                            if role_email(val) and not row["email"]:
                                row["email"] = field(val, url, f"mailto:{val}")
                            if role_email(val):
                                snippets.append(f"mailto:{val}")
                        elif href.startswith("tel:"):
                            val = href[4:].split("?", 1)[0]
                            if valid_phone(val) and not row["phone"]:
                                row["phone"] = field(val, url, f"tel:{val}")
                            if valid_phone(val):
                                snippets.append(f"Business contact phone: {val}")
                        else:
                            absolute = urljoin(url, href)
                            for key in ("linkedin", "instagram"):
                                if profile_link(absolute, key):
                                    snippets.append(absolute)
                                    if not row[key]:
                                        # Prefer organization profiles; only model can associate people later.
                                        if key == "linkedin" and "/in/" in urlsplit(absolute).path:
                                            continue
                                        row[key] = field(absolute, url, f"Link: {absolute}")
                    sources[str(inspected)] = {"url": url, "text": "\n".join(snippets)[:20000]}
                except (DiscoveryError, OSError, ValueError, http.client.HTTPException, BrowserError):
                    skipped += 1
        finally:
            context.close()
            browser.close()
    return sources, inspected, skipped


def self_test():
    kind, city, small = parse_query("Find dental clinics in Lucknow")
    assert (kind, city, small) == ("dentist", "Lucknow", False)
    assert parse_query("Small hotels in mumbai") == ("hotel", "mumbai", True)
    assert parse_query("Find me small-scale software companies in Delhi") == ("software", "Delhi", True)
    assert parse_query("Hotels in Mumbai") == ("hotel", "Mumbai", False)
    q = overpass_query(kind, city)
    assert '[maxsize:' not in q and 'out tags 50;' in q and 'around:' not in q
    assert 'nwr["amenity"="dentist"]["name"](' in q
    assert 'area.country' not in overpass_query("dentist", "Mumbai")
    assert 'around.centres:12000' in overpass_query(kind, "Pune")
    for bad in ['dental clinics in X";out;', 'unknown in Lucknow']:
        try:
            parse_query(bad)
        except DiscoveryError:
            pass
        else:
            raise AssertionError("Invalid query accepted")
    data = {"elements": [{"type": "node", "id": 1, "tags": {"place": "city", "name": city}},
                         {"type": "node", "id": 2, "tags": {"name": "Example Clinic", "amenity": "dentist",
                          "contact:email": "info@example.test", "phone": "+91 1234567890"}}]}
    rows = osm_results(data, city)
    assert len(rows) == 1 and rows[0]["email"]["value"] == "info@example.test"
    assert rows[0]["person"] is None and rows[0]["location"] is None
    assert not role_email("person@example.test")
    hotels = {"elements": [
        {"type": "node", "id": 11, "tags": {"name": "Unknown size", "tourism": "hotel", "website": "https://example.test"}},
        {"type": "node", "id": 12, "tags": {"name": "Small example", "tourism": "hotel", "rooms": "24"}},
        {"type": "node", "id": 13, "tags": {"name": "Large example", "tourism": "hotel", "rooms": "120"}},
        {"type": "node", "id": 14, "tags": {"name": "Conflicting counts", "tourism": "hotel", "rooms": "30", "capacity:rooms": "80"}},
    ]}
    filtered = osm_results(hotels, "Mumbai", "hotel", True)
    assert [r["name"]["value"] for r in filtered] == ["Small example", "Unknown size", "Conflicting counts"]
    assert filtered[0]["room_count"]["value"] == "24"
    assert all(r["room_count"] is None for r in filtered[1:])
    assert len(osm_results(hotels, "Mumbai", "hotel", False)) == 4
    for url in ("http://example.org:8080", "https://instagram.com/anything"):
        try:
            safe_parts(url, True)
        except DiscoveryError:
            pass
        else:
            raise AssertionError("Blocked URL accepted")
    for raw, expected in [
        (b'{"elements":[],"remark":"runtime error: Query run out of memory"}', "memory limit"),
        (b'{"elements":[],"remark":"runtime error: Query timed out"}', "timed out"),
        (b'<html>Gateway</html>', "malformed JSON"),
        (b'{"other":[]}', "without a result list"),
    ]:
        try:
            response_payload(200, "application/json", raw)
        except SourceUnavailable as exc:
            assert expected in str(exc)
        else:
            raise AssertionError("Incomplete provider response accepted")
    # Simulate the reported 502 and verify subsequent clicks do not hit the provider.
    global request_document, _retry_after
    original = request_document
    calls = []
    def failing(*args, **kwargs):
        calls.append(args[0])
        return 502, "text/plain", b"Unavailable"
    try:
        request_document = failing
        _retry_after = 0.0
        for _ in range(2):
            try:
                discover("dental clinics in Mumbai")
            except SourceUnavailable:
                pass
            else:
                raise AssertionError("Upstream 502 was not reported")
        assert calls == [OVERPASS]
        _retry_after = 0.0
        request_document = lambda *a, **k: (200, "application/json", json.dumps({"elements": []}).encode())
        assert discover("dental clinics in Mumbai") == ([], "Mumbai", False, "dentist")
        assert discover("Small hotels in mumbai") == ([], "mumbai", True, "hotel")
    finally:
        request_document = original
        _retry_after = 0.0
    print("Offline discovery checks passed.")
