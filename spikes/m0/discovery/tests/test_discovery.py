"""Behavior tests for the LEADS-032 discovery replay spike.

Seam under test: the module/CLI boundary in discovery.py. Tests assert the
version-1 candidate contract, explicit unknown/error states and provenance,
not internal helpers.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

SPIKE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SPIKE_DIR))

import discovery  # noqa: E402

FIXTURES = SPIKE_DIR / "fixtures"
ATTRIBUTION = (
    "Synthetic fixture for replay only; not a real directory, license or business record."
)


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def recorded_ok() -> dict:
    return discovery.normalize_recorded_response(
        load_fixture("recorded_directory_ok.json"),
        query="precision manufacturers in Pune",
    )


# --- Recorded source responses -------------------------------------------------


def test_recorded_ok_normalizes_contract_fields() -> None:
    result = recorded_ok()

    assert result["schema_version"] == 1
    assert result["mode"] == "recorded_source_query"
    assert result["result_status"] == "ok"
    assert result["query"] == "precision manufacturers in Pune"
    assert len(result["candidates"]) == 3

    acme = result["candidates"][0]
    assert acme["name"] == "Acme Precision Works"
    assert acme["website_url"] == "https://www.acme-precision.example/products?b=2"
    assert acme["result_status"] == "found"
    assert acme["source_url"] == "https://directory.example/records/rec-001"
    assert acme["observed_at"] == "2026-12-04T09:15:00Z"
    assert acme["attribution"] == ATTRIBUTION
    assert acme["candidate_id"].startswith("cand_")
    # Observed time is UTC and parseable, not a rendered local timestamp.
    assert datetime.fromisoformat(acme["observed_at"].replace("Z", "+00:00"))


def test_missing_website_is_explicitly_not_discovered() -> None:
    bharat = recorded_ok()["candidates"][1]

    assert bharat["name"] == "Bharat Tooling"
    assert bharat["website_url"] is None
    assert bharat["result_status"] == "not_discovered"


def test_scheme_is_added_only_as_a_normalization_hint() -> None:
    chakan = recorded_ok()["candidates"][2]

    assert chakan["website_url"] == "https://chakan-components.example"


def test_invalid_website_is_kept_with_explicit_status() -> None:
    payload = {
        "source_id": "synthetic_directory_v1",
        "attribution": "Synthetic fixture.",
        "query": "q",
        "status": "ok",
        "records": [
            {
                "record_id": "r1",
                "name": "Bad Link Co",
                "website": "javascript:alert(1)",
                "record_url": "https://directory.example/records/r1",
                "observed_at": "2026-12-04T00:00:00Z",
            }
        ],
    }

    result = discovery.normalize_recorded_response(payload, query="q")
    candidate = result["candidates"][0]

    assert candidate["website_url"] is None
    assert candidate["result_status"] == "invalid_website"


def test_duplicate_record_removed_but_similar_names_not_merged() -> None:
    payload = {
        "source_id": "synthetic_directory_v1",
        "attribution": "Synthetic fixture.",
        "query": "q",
        "status": "ok",
        "records": [
            {
                "record_id": "r1",
                "name": "Good Co",
                "website": "good.example",
                "record_url": "https://directory.example/records/r1",
                "observed_at": "2026-12-04T00:00:00Z",
            },
            {
                "record_id": "r1",
                "name": "Good Co",
                "website": "good.example",
                "record_url": "https://directory.example/records/r1",
                "observed_at": "2026-12-04T00:00:00Z",
            },
            {
                "record_id": "r2",
                "name": "Same Name Co",
                "website": "one.example",
                "record_url": "https://directory.example/records/r2",
                "observed_at": "2026-12-04T00:00:00Z",
            },
            {
                "record_id": "r3",
                "name": "Same Name Co",
                "website": "two.example",
                "record_url": "https://directory.example/records/r3",
                "observed_at": "2026-12-04T00:00:00Z",
            },
        ],
    }

    result = discovery.normalize_recorded_response(payload, query="q")
    names_and_sites = [(c["name"], c["website_url"]) for c in result["candidates"]]

    assert len(result["candidates"]) == 3
    assert ("Same Name Co", "https://one.example") in names_and_sites
    assert ("Same Name Co", "https://two.example") in names_and_sites
    assert len(result["duplicates_removed"]) == 1
    assert len({c["candidate_id"] for c in result["candidates"]}) == 3


def test_malformed_rows_are_reported_without_losing_valid_rows() -> None:
    payload = {
        "source_id": "synthetic_directory_v1",
        "attribution": "Synthetic fixture.",
        "query": "q",
        "status": "ok",
        "records": [
            {
                "record_id": "r1",
                "name": "Good Co",
                "website": "good.example",
                "record_url": "https://directory.example/records/r1",
                "observed_at": "2026-12-04T00:00:00Z",
            },
            {
                "record_id": "r2",
                "name": "",
                "website": "",
                "record_url": "https://directory.example/records/r2",
                "observed_at": "2026-12-04T00:00:00Z",
            },
            {
                "record_id": "r3",
                "name": "Bad Time Co",
                "website": "badtime.example",
                "record_url": "https://directory.example/records/r3",
                "observed_at": "yesterday",
            },
        ],
    }

    result = discovery.normalize_recorded_response(payload, query="q")

    assert [c["name"] for c in result["candidates"]] == ["Good Co"]
    assert len(result["invalid_rows"]) == 2
    assert {row["row"] for row in result["invalid_rows"]} == {2, 3}
    assert result["result_status"] == "partial"


def test_empty_records_are_an_empty_result_not_an_error() -> None:
    payload = {
        "source_id": "synthetic_directory_v1",
        "attribution": "Synthetic fixture.",
        "query": "q",
        "status": "ok",
        "records": [],
    }

    result = discovery.normalize_recorded_response(payload, query="q")

    assert result["result_status"] == "empty"
    assert result["candidates"] == []


@pytest.mark.parametrize("status", ["blocked", "quota_exhausted", "policy_denied"])
def test_non_ok_source_outcomes_stay_explicit(status: str) -> None:
    payload = {
        "source_id": "synthetic_directory_v1",
        "attribution": "Synthetic fixture.",
        "query": "q",
        "status": status,
        "records": [],
    }

    result = discovery.normalize_recorded_response(payload, query="q")

    assert result["result_status"] == status
    assert result["candidates"] == []


def test_recorded_query_mismatch_is_rejected() -> None:
    with pytest.raises(ValueError, match="recorded response is for query"):
        discovery.normalize_recorded_response(
            load_fixture("recorded_directory_ok.json"),
            query="bakeries in Delhi",
        )


# --- Operator seed CSVs -------------------------------------------------_______


def test_seed_csv_normalizes_provenance_and_unknowns() -> None:
    result = discovery.load_seeds_csv(FIXTURES / "seeds_ok.csv")

    assert result["schema_version"] == 1
    assert result["mode"] == "operator_seeds"
    assert result["result_status"] == "ok"
    assert [c["name"] for c in result["candidates"]] == [
        "Deccan Pumps",
        "Kothrud Motors",
        '=HYPERLINK("https://example.test","Suspicious")',
    ]
    assert all(c["attribution"] == "operator_provided_seed" for c in result["candidates"])

    pumps, motors, _formula = result["candidates"]
    assert pumps["website_url"] == "https://deccan-pumps.example"
    assert pumps["source_url"] == "https://example.org/seed-list-1"
    assert motors["website_url"] is None
    assert motors["result_status"] == "not_discovered"


def test_seed_formula_like_name_is_not_interpreted() -> None:
    formula = discovery.load_seeds_csv(FIXTURES / "seeds_ok.csv")["candidates"][2]

    assert formula["name"] == '=HYPERLINK("https://example.test","Suspicious")'


def test_seed_malformed_rows_and_duplicates_are_separate_outcomes() -> None:
    result = discovery.load_seeds_csv(FIXTURES / "seeds_malformed.csv")

    assert len(result["invalid_rows"]) == 1
    assert result["invalid_rows"][0]["row"] == 1
    assert len(result["duplicates_removed"]) == 1
    assert [c["name"] for c in result["candidates"]] == ["Valid Co"]
    assert result["candidates"][0]["result_status"] == "invalid_website"
    assert result["candidates"][0]["website_url"] is None
    assert result["result_status"] == "partial"


def test_seed_capture_time_defaults_only_when_absent() -> None:
    rows = [
        {"business_name": "Now Co", "website_url": "now.example", "source_url": ""},
        {
            "business_name": "Known Time Co",
            "website_url": "known.example",
            "source_url": "https://example.org/seed-list-3",
            "observed_at": "2026-12-04T10:00:00Z",
        },
    ]

    result = discovery.normalize_seed_rows(rows, captured_at="2026-12-05T08:30:00Z")

    assert result["candidates"][0]["observed_at"] == "2026-12-05T08:30:00Z"
    assert result["candidates"][1]["observed_at"] == "2026-12-04T10:00:00Z"


def test_seed_csv_requires_business_name_column() -> None:
    with pytest.raises(ValueError, match="business_name"):
        discovery.normalize_seed_rows([{"website_url": "example.com"}])


# --- CLI and determinism ------------------------------------------------------


def test_cli_emits_json_for_recorded_fixture(capsys: pytest.CaptureFixture[str]) -> None:
    rc = discovery.main(
        [
            "--fixture",
            str(FIXTURES / "recorded_directory_ok.json"),
            "--query",
            "precision manufacturers in Pune",
        ]
    )

    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema_version"] == 1
    assert len(payload["candidates"]) == 3


def test_cli_blocked_outcome_uses_nonzero_exit(capsys: pytest.CaptureFixture[str]) -> None:
    rc = discovery.main(
        [
            "--fixture",
            str(FIXTURES / "recorded_directory_blocked.json"),
            "--query",
            "precision manufacturers in Pune",
        ]
    )

    assert rc == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["result_status"] == "blocked"


def test_cli_reports_query_mismatch_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    rc = discovery.main(
        [
            "--fixture",
            str(FIXTURES / "recorded_directory_ok.json"),
            "--query",
            "bakeries in Delhi",
        ]
    )

    assert rc == 1
    assert "bakeries in Delhi" in capsys.readouterr().err


def test_normalization_is_deterministic() -> None:
    payload = load_fixture("recorded_directory_ok.json")

    first = discovery.normalize_recorded_response(payload, query="precision manufacturers in Pune")
    second = discovery.normalize_recorded_response(payload, query="precision manufacturers in Pune")

    assert first == second
