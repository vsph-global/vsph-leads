"""Convert hosted search reports into explicitly unverified demo candidates."""
import json
import re
import ipaddress
import browser_discovery as browser

FIELDS = ("name", "location", "website", "phone", "email", "person", "role", "linkedin", "instagram", "size")
DIRECTORIES = ("booking.com", "tripadvisor.com", "tripadvisor.in", "agoda.com", "justdial.com",
               "makemytrip.com", "goibibo.com", "expedia.com", "yelp.com", "indiamart.com",
               "wikipedia.org", "hotels.com", "trivago.com", "trivago.in", "yellowpages.com")
CITATION = re.compile(r"[【〖]\d+†[^】〗]{1,80}[】〗]")


class ReportError(Exception):
    pass


def clean(value, limit):
    if not isinstance(value, str):
        return ""
    value = CITATION.sub("", value).strip()
    return value if 0 < len(value) <= limit and not any(ord(c) < 32 for c in value) else ""


def url_valid(value, official=False):
    try:
        p, host = browser.safe_parts(value, website=official)
        if "." not in host or host.endswith((".local", ".localhost", ".internal", ".test", ".invalid")):
            return False
        try:
            if not ipaddress.ip_address(host).is_global:
                return False
        except ValueError:
            pass
        if official and any(host == d or host.endswith("." + d) for d in DIRECTORIES):
            return False
        return True
    except (browser.DiscoveryError, ValueError, UnicodeError):
        return False


def field(raw, kind):
    if not isinstance(raw, dict):
        return None
    value = clean(raw.get("value"), 300)
    url = clean(raw.get("url"), 2048)
    quote = clean(raw.get("quote"), 500)
    if not value or not url_valid(url) or not quote or value.casefold() in {"unknown", "not found", "n/a", "null"}:
        return None
    if kind == "website" and not url_valid(value, official=True):
        return None
    if kind == "phone" and not browser.valid_phone(value):
        return None
    if kind == "email" and not browser.role_email(value):
        return None
    if kind in ("linkedin", "instagram") and not browser.profile_link(value, kind):
        return None
    return {"value": value, "url": url, "quote": quote, "origin": "Search reported; not independently verified"}


def parse_report(content):
    if not isinstance(content, str) or len(content) > 60000:
        raise ReportError("Search answer exceeded the supported format.")
    text = content.strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ReportError("Live search returned text rather than structured candidates. Try a narrower query.")
    try:
        report = json.loads(text[start:end+1])
    except ValueError as exc:
        raise ReportError("Live search returned malformed candidate data. Try a narrower query.") from exc
    if not isinstance(report, dict) or not isinstance(report.get("businesses"), list):
        raise ReportError("Live search returned an unexpected candidate format.")
    rows, seen = [], set()
    for entry in report["businesses"][:20]:
        if not isinstance(entry, dict):
            continue
        row = {key: field(entry.get(key), key) for key in FIELDS}
        if not row["name"]:
            continue
        if not row["person"] or not row["role"] or row["person"]["url"] != row["role"]["url"]:
            row["person"] = row["role"] = None
        elif (row["person"]["value"].casefold() not in row["role"]["quote"].casefold()
              or row["role"]["value"].casefold() not in row["person"]["quote"].casefold()):
            row["person"] = row["role"] = None
        identity = (row["name"]["value"].casefold(), row["location"]["value"].casefold() if row["location"] else "")
        if identity in seen:
            continue
        seen.add(identity)
        rows.append(row)
    if report["businesses"] and not rows:
        raise ReportError("Search returned no candidates with usable source URLs.")
    return rows[:5]


def enrich_candidates(rows):
    before = [{key: row.get(key) for key in FIELDS} for row in rows]
    _, inspected, skipped = browser.enrich(rows)
    for row, old in zip(rows, before):
        for key in FIELDS:
            if not old[key] and row.get(key):
                row[key]["origin"] = "Observed on inspected website; association needs review"
    return inspected, skipped


def self_test():
    def f(value, url="https://example.org/"):
        return {"value": value, "url": url, "quote": "Source passage: " + value}
    raw = {"businesses": [
        {"name": f("Example Hotel"), "website": f("https://booking.com/hotel/demo"),
         "phone": f("+91 1234567890"), "email": f("person@example.org"), "person": f("Example Person")},
        {"name": f("Example Hotel")},
        {"name": f("Bad URL", "javascript:alert(1)")},
        {"name": f("Another Hotel"), "website": f("https://example.org/"), "email": f("info@example.org")},
    ]}
    rows = parse_report(json.dumps(raw))
    assert len(rows) == 2 and rows[0]["website"] is None and rows[0]["email"] is None
    assert rows[0]["person"] is None and rows[0]["phone"]["value"] == "+91 1234567890"
    assert rows[1]["email"]["value"] == "info@example.org"
    assert rows[1]["name"]["origin"].startswith("Search reported")
    assert not url_valid("http://127.0.0.1/") and not url_valid("https://user:pass@example.org/")
    assert parse_report('{"businesses":[]}') == []
    try:
        parse_report("not JSON")
    except ReportError:
        pass
    else:
        raise AssertionError("Invalid report accepted")
    print("Offline candidate parsing checks passed. No network calls.")
