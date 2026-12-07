"""Offline, conservative contact evidence extraction from synthetic fixtures."""
import argparse
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

MAX_FIXTURE = 262144
MAX_PAGE = 32768
MAX_PAGES = 16
MAX_DEPTH = 64
MAX_LINES = 512
ROLES = {"owner": 1, "founder": 1, "managing director": 1,
         "head of digital": 2, "head of marketing": 2, "marketing manager": 3,
         "business development manager": 3, "operations manager": 4}
MAILBOXES = {"sales", "business", "enquiries", "inquiries", "contact", "info", "hello"}
LIMIT = "Synthetic supplied evidence only; ownership, freshness and deliverability not verified."


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def identity(value: object) -> str:
    require(isinstance(value, str) and re.fullmatch(r"synthetic-[a-z0-9-]{1,64}", value) is not None,
            "invalid synthetic candidate ID")
    return value


def stamp(value: object) -> str:
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value) is not None,
            "expected UTC timestamp")
    datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return value


def origin(value: object) -> tuple[str, str]:
    require(isinstance(value, str) and len(value) <= 512 and re.fullmatch(r"https?://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9/_\-.]*)?", value) is not None,
            "expected synthetic HTTP(S) URL without credentials, query or fragment")
    parts = urlsplit(value)
    host = parts.hostname or ""
    require(host.endswith(".test") and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")),
            "expected synthetic .test hostname")
    return parts.scheme, host


class Blocks(HTMLParser):
    """Extract simple text blocks; reject malformed nesting, never inspect link targets."""
    BLOCK = {"html", "body", "main", "section", "article", "div", "p", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr", "header", "footer", "address",
             "table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td"}
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    OMIT = {"head", "script", "style", "template", "noscript", "iframe", "svg", "object", "form", "button", "select", "textarea", "blockquote", "q", "pre", "code"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.lines: list[str] = []
        self.pending: list[str] = []

    def flush(self) -> None:
        if self.pending:
            self.lines.append("".join(self.pending))
            self.pending.clear()
            require(len(self.lines) <= MAX_LINES, "too many text blocks")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        hidden = any(flag for _, flag in self.stack) or tag in self.OMIT or any(
            key in {"hidden", "style", "inert"} or (key == "aria-hidden" and (val or "").lower() == "true")
            for key, val in attrs)
        if tag in self.BLOCK and not hidden:
            self.flush()
        if tag not in self.VOID:
            self.stack.append((tag, hidden))
            require(len(self.stack) <= MAX_DEPTH, "HTML nesting limit")

    def handle_endtag(self, tag: str) -> None:
        require(bool(self.stack) and self.stack[-1][0] == tag, "malformed HTML nesting")
        _, hidden = self.stack.pop()
        if tag in self.BLOCK and not hidden:
            self.flush()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        require(tag in self.VOID, "self-closing non-void HTML tag")
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if not any(flag for _, flag in self.stack):
            self.pending.append(data)

    def finish(self) -> list[str]:
        self.close()
        require(not self.stack, "unclosed HTML tag")
        self.flush()
        return self.lines


def extract(document: object) -> dict:
    """Return M0 v1 contact observations, or reject invalid fixture input."""
    require(isinstance(document, dict), "fixture must be an object")
    candidate = identity(document.get("candidate_id"))
    name = document.get("company_name")
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*", name) is not None and len(name) <= 80,
            "expected explicit synthetic company name")
    website = document.get("website_url")
    target = origin(website)
    captured = stamp(document.get("captured_at"))
    pages = document.get("pages")
    require(isinstance(pages, list) and len(pages) <= MAX_PAGES, "invalid page count")
    pattern = re.compile(re.escape(name) + r" (business enquiries|business inquiries|public role):\s*(.*)", re.IGNORECASE | re.ASCII)
    found: dict[tuple[str, str], tuple[int, dict]] = {}
    unknown: dict[str, dict] = {}
    accepted: list[tuple[str, str]] = []
    total = 0
    for page in pages:
        require(isinstance(page, dict), "page must be an object")
        page_id = identity(page.get("candidate_id"))
        url = page.get("source_url")
        source = origin(url)
        time = stamp(page.get("captured_at"))
        content = page.get("content")
        kind = page.get("format")
        require(isinstance(content, str) and kind in ("text", "html"), "invalid page content or format")
        size = len(content.encode("utf-8"))
        total += size
        require(size <= MAX_PAGE and total <= MAX_FIXTURE, "fixture content limit")
        if page_id != candidate or source != target:
            continue
        accepted.append((url, time))
        if kind == "html":
            parser = Blocks()
            parser.feed(content)
            lines = parser.finish()
        else:
            lines = content.splitlines()
        require(len(lines) <= MAX_LINES, "too many text blocks")
        for line in lines:
            line = " ".join(line.split())
            match = pattern.fullmatch(line)
            if not match:
                continue
            label, value = (part.lower() for part in match.groups())
            if label == "public role" and value in ROLES:
                field, rank, reason = "role", ROLES[value], "Explicit public business role relevant to website/service decisions."
            elif label != "public role" and value.count("@") == 1 and value.split("@")[0] in MAILBOXES and value.split("@")[1] == target[1]:
                field, rank, reason = "channel", 5, "Explicit official business enquiry label and same-host role mailbox."
            else:
                item = {"status": "unknown", "source_url": url, "captured_at": time,
                        "excerpt": "Unsupported or ambiguous labelled contact evidence (value omitted).",
                        "relevance_reason": "No supported contact claim from this label.", "limitations": [LIMIT]}
                if url not in unknown or time > unknown[url]["captured_at"]:
                    unknown[url] = item
                continue
            item = {"status": "supported", field: value, "source_url": url, "captured_at": time,
                    "excerpt": line, "relevance_reason": reason, "limitations": [LIMIT]}
            key = (field, value)
            previous = found.get(key)
            if previous is None or time > previous[1]["captured_at"] or (time == previous[1]["captured_at"] and (url, line) < (previous[1]["source_url"], previous[1]["excerpt"])):
                found[key] = (rank, item)
    contacts = [item for _, item in sorted(found.values(), key=lambda pair: (pair[0], pair[1].get("role", pair[1].get("channel", ""))))]
    contacts.extend(unknown[url] for url in sorted(unknown))
    if not contacts:
        url, time = max(accepted, key=lambda pair: (pair[1], pair[0])) if accepted else (website, captured)
        contacts.append({"status": "unknown", "source_url": url, "captured_at": time,
                         "excerpt": "No supported contact evidence.", "relevance_reason": "No explicitly attributed eligible channel or role found.",
                         "limitations": [LIMIT, "No matching source examined; URL/time are fixture target metadata." if not accepted else "Unknown is not proof that contacts do not exist."]})
    return {"schema_version": 1, "candidate_id": candidate, "contacts": contacts}


def strict_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise ValueError("non-standard JSON constant")


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fixture", type=Path, required=True)
    args = cli.parse_args()
    try:
        with args.fixture.open("rb") as handle:
            raw = handle.read(MAX_FIXTURE + 1)
        require(len(raw) <= MAX_FIXTURE, "fixture byte limit")
        result = extract(json.loads(raw.decode("utf-8"), object_pairs_hook=strict_object,
                                    parse_constant=reject_constant))
    except (ValueError, OSError, RecursionError):
        print("Invalid or unavailable synthetic contact fixture", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
