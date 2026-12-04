"""LEADS-032 discovery feasibility spike.

Replays a recorded approved-source response or normalizes operator seed CSVs
into the M0 fixture-only candidate contract v1. Synthetic fixtures only; this
module never makes a live network request.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA_VERSION = 1
SOURCE_STATUSES = {"ok", "blocked", "quota_exhausted", "policy_denied"}
TRACKING_KEYS = {"gclid", "fbclid", "msclkid", "yclid", "mc_cid", "mc_eid"}


def _format_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _utc_now() -> str:
    return _format_utc(datetime.now(timezone.utc))


def _parse_observed_at(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing observed_at")
    raw = value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"invalid observed_at: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"observed_at must include a UTC offset: {value!r}")
    return _format_utc(parsed)


def _is_tracking(key: str) -> bool:
    lowered = key.lower()
    return lowered.startswith("utm_") or lowered in TRACKING_KEYS


def normalize_website(value: object) -> tuple[str | None, str]:
    """Return (normalized URL, status) with status found/not_discovered/invalid_website."""
    if value is None:
        return None, "not_discovered"
    if not isinstance(value, str):
        return None, "invalid_website"
    raw = value.strip()
    if not raw:
        return None, "not_discovered"
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parts = urlsplit(raw)
        scheme = parts.scheme.lower()
        if scheme not in {"http", "https"} or not parts.hostname:
            return None, "invalid_website"
        host = parts.hostname.lower().encode("idna").decode("ascii")
        port = parts.port
    except (ValueError, UnicodeError):
        return None, "invalid_website"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = host
    if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    query = urlencode(
        [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if not _is_tracking(key)]
    )
    return urlunsplit((scheme, netloc, parts.path, query, "")), "found"


def _candidate_id(source_id: str, key: str) -> str:
    digest = hashlib.sha256(f"{source_id}|{key}".encode("utf-8")).hexdigest()[:16]
    return f"cand_{digest}"


def normalize_recorded_response(payload: object, query: str | None = None) -> dict:
    """Normalize a recorded source response into the v1 candidate contract."""
    if not isinstance(payload, dict):
        raise ValueError("recorded response must be a JSON object")
    status = payload.get("status", "ok")
    if status not in SOURCE_STATUSES:
        raise ValueError(f"unsupported recorded status: {status!r}")
    source_id = str(payload.get("source_id") or "unknown_source")
    attribution = str(payload.get("attribution") or "unknown attribution")
    recorded_query = payload.get("query")
    if query is not None and recorded_query is not None and query != recorded_query:
        raise ValueError(f"recorded response is for query {recorded_query!r}, not {query!r}")

    result: dict = {
        "schema_version": SCHEMA_VERSION,
        "mode": "recorded_source_query",
        "source_id": source_id,
        "query": recorded_query if query is None else query,
        "result_status": status,
        "candidates": [],
        "invalid_rows": [],
        "duplicates_removed": [],
        "limitations": (
            "Replay of a synthetic recorded response; no live source request was made. "
            "not_discovered does not prove a website is absent."
        ),
    }
    if status != "ok":
        return result

    records = payload.get("records", [])
    if not isinstance(records, list):
        raise ValueError("recorded response 'records' must be a list")

    seen_record_ids: set[str] = set()
    for row_number, record in enumerate(records, start=1):
        try:
            if not isinstance(record, dict):
                raise ValueError("record is not an object")
            name = record.get("name")
            record_id = record.get("record_id")
            record_url = record.get("record_url")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("missing name")
            if not isinstance(record_id, str) or not record_id.strip():
                raise ValueError("missing record_id")
            if not isinstance(record_url, str) or not record_url.strip():
                raise ValueError("missing record_url")
            observed_at = _parse_observed_at(record.get("observed_at"))
        except ValueError as exc:
            result["invalid_rows"].append({"row": row_number, "reason": str(exc)})
            continue

        if record_id in seen_record_ids:
            result["duplicates_removed"].append(
                {"row": row_number, "reason": f"duplicate record_id {record_id}"}
            )
            continue
        seen_record_ids.add(record_id)

        website_url, website_status = normalize_website(record.get("website"))
        result["candidates"].append(
            {
                "candidate_id": _candidate_id(source_id, record_id),
                "name": name.strip(),
                "website_url": website_url,
                "source_url": record_url.strip(),
                "observed_at": observed_at,
                "attribution": attribution,
                "result_status": website_status,
            }
        )

    if result["invalid_rows"]:
        result["result_status"] = "partial"
    elif not result["candidates"]:
        result["result_status"] = "empty"
    return result


def normalize_seed_rows(rows: list[dict], captured_at: str | None = None) -> dict:
    """Normalize operator seed rows; observed_at defaults to the capture time."""
    if rows and any(isinstance(row, dict) and "business_name" not in row for row in rows):
        raise ValueError("seed rows require a business_name column")
    captured = _parse_observed_at(captured_at) if captured_at else _utc_now()

    result: dict = {
        "schema_version": SCHEMA_VERSION,
        "mode": "operator_seeds",
        "source_id": "operator_seed",
        "query": None,
        "result_status": "empty",
        "candidates": [],
        "invalid_rows": [],
        "duplicates_removed": [],
        "limitations": (
            "Operator-provided synthetic seeds; no live lookup was made. "
            "not_discovered does not prove a website is absent."
        ),
    }

    seen: set[str] = set()
    for row_number, row in enumerate(rows, start=1):
        try:
            if not isinstance(row, dict):
                raise ValueError("row is not an object")
            name = row.get("business_name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("missing business_name")
            name = name.strip()
            source_url = row.get("source_url")
            if source_url is not None and not isinstance(source_url, str):
                raise ValueError("invalid source_url")
            source_url = (source_url or "").strip() or None
            observed_raw = row.get("observed_at")
            observed_at = _parse_observed_at(observed_raw) if observed_raw not in (None, "") else captured
        except ValueError as exc:
            result["invalid_rows"].append({"row": row_number, "reason": str(exc)})
            continue

        website_raw = row.get("website_url")
        website_url, website_status = normalize_website(website_raw)
        # Exact duplicates only; similar names are never merged into one identity.
        dedupe_key = f"{name.lower()}|{website_raw.strip() if isinstance(website_raw, str) else ''}"
        if dedupe_key in seen:
            result["duplicates_removed"].append(
                {"row": row_number, "reason": "duplicate name and website"}
            )
            continue
        seen.add(dedupe_key)

        result["candidates"].append(
            {
                "candidate_id": _candidate_id("operator_seed", dedupe_key),
                "name": name,
                "website_url": website_url,
                "source_url": source_url,
                "observed_at": observed_at,
                "attribution": "operator_provided_seed",
                "result_status": website_status,
            }
        )

    if result["invalid_rows"]:
        result["result_status"] = "partial"
    elif result["candidates"]:
        result["result_status"] = "ok"
    return result


def load_seeds_csv(path: Path, captured_at: str | None = None) -> dict:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = [name.strip() for name in (reader.fieldnames or []) if isinstance(name, str)]
        if "business_name" not in fieldnames:
            raise ValueError("seed CSV requires a business_name column")
        rows = [
            {key.strip() if isinstance(key, str) else key: value for key, value in row.items()}
            for row in reader
        ]
    return normalize_seed_rows(rows, captured_at=captured_at)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Replay a recorded discovery response or normalize operator seeds."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", type=Path, help="recorded source response JSON")
    source.add_argument("--seeds", type=Path, help="operator seed CSV")
    parser.add_argument("--query", help="sector/location query; required with --fixture")
    args = parser.parse_args(argv)

    if args.fixture and not args.query:
        parser.error("--query is required with --fixture")
    if args.seeds and args.query:
        parser.error("--query only applies to --fixture")

    try:
        if args.fixture:
            payload = json.loads(args.fixture.read_text(encoding="utf-8"))
            result = normalize_recorded_response(payload, query=args.query)
        else:
            result = load_seeds_csv(args.seeds)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if result["result_status"] in {"ok", "empty", "partial"} else 3


if __name__ == "__main__":
    raise SystemExit(main())
