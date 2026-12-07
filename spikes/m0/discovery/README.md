# LEADS-032 — Business discovery feasibility spike

**Status:** M0 feasibility experiment. Synthetic replay only; **no live source requests**.  
**Historical scope:** `spikes/m0/discovery/**` and [retired record](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-032-business-discovery-probe.md); no current assignment.

Proves that a recorded approved-source response or an operator seed CSV can be
turned into normalized, provenance-carrying candidate hints for the M0
fixture-only contract v1, with explicit unknown and failure states.

**Not a production adapter.** This is not a source adapter, identity resolver,
persistence layer or production CLI.

## Files

| Path | Purpose |
| --- | --- |
| `discovery.py` | Recorded-response replay, seed CSV normalization, CLI |
| `fixtures/recorded_directory_ok.json` | Synthetic recorded response with a found site, a missing site and a scheme-less host |
| `fixtures/recorded_directory_blocked.json` | Source-denied outcome |
| `fixtures/recorded_directory_quota.json` | Quota-exhausted outcome |
| `fixtures/seeds_ok.csv` | Operator seeds, including a formula-like name |
| `fixtures/seeds_malformed.csv` | Missing-name row, invalid website, exact duplicate |
| `fixtures/expected_candidates.json` | Sample output for the recorded OK fixture (documentation only) |
| `tests/test_discovery.py` | Behavior tests at the module/CLI seam |
| `SOURCE_COMPARISON.md` | Source terms, coverage, cost and recommendation |

## Quick start (PowerShell)

```powershell
python spikes/m0/discovery/discovery.py --fixture spikes/m0/discovery/fixtures/recorded_directory_ok.json --query "precision manufacturers in Pune"
python spikes/m0/discovery/discovery.py --seeds spikes/m0/discovery/fixtures/seeds_ok.csv
python -m pytest spikes/m0/discovery/tests -q
```

Observed on 2026-12-04 with Python 3.12.3 / pytest 9.1.1: `20 passed`.

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | `ok`, `empty` or `partial` result written to stdout as JSON |
| `1` | Invalid input (missing file, bad JSON, query mismatch, bad CSV header) |
| `3` | Source outcome `blocked`, `quota_exhausted` or `policy_denied` |

## Input contract

Recorded response (`--fixture`, JSON):

```json
{
  "source_id": "synthetic_directory_v1",
  "attribution": "who produced the record and under what terms",
  "query": "precision manufacturers in Pune",
  "status": "ok | blocked | quota_exhausted | policy_denied",
  "records": [
    {
      "record_id": "rec-001",
      "name": "Acme Precision Works",
      "website": "https://example.test",
      "record_url": "https://directory.example/records/rec-001",
      "observed_at": "2026-12-04T09:15:00Z"
    }
  ]
}
```

- `--query` is required and must match the size query recorded in the fixture.
  A mismatch exits `1` so evidence cannot be attributed to the wrong query.
- `record_id`, `name`, `record_url` and a UTC `observed_at` are required.
  `website` may be empty, null or invalid; the candidate is still returned with
  an explicit website status.

Operator seeds (`--seeds`, CSV, UTF-8; BOM tolerated):

```csv
business_name,website_url,industry,city,region,country,source_url,observed_at
Deccan Pumps,https://deccan-pumps.example,pumps,Pune,Maharashtra,IN,https://example.org/seed-list-1,2026-12-04T10:00:00Z
```

- `business_name` is the only required column.
- `source_url` may be empty; it is emitted as `null`.
- `observed_at` (UTC) is optional; when absent the import capture time is used
  and documented in the output.
- Columns outside the contract are currently ignored; no location data is
  emitted in contract v1.
- CSV is parsed as data only. Formula-like values such as
  `=HYPERLINK(...)` are preserved literally and never evaluated.

## Output contract (v1)

Top level: `schema_version`, `mode` (`recorded_source_query` |
`operator_seeds`), `source_id`, `query`, `result_status`, `candidates`,
`invalid_rows`, `duplicates_removed`, `limitations`.

Each candidate:

| Field | Meaning |
| --- | --- |
| `candidate_id` | Deterministic `cand_` + 16 hex chars from source and record identity |
| `name` | Record name |
| `website_url` | Normalized HTTP(S) URL or `null` |
| `source_url` | Source record URL or `null` for seeds without one |
| `observed_at` | UTC ISO-8601 with `Z` |
| `attribution` | Source attribution or `operator_provided_seed` |
| `result_status` | `found`, `not_discovered` or `invalid_website` |

Top-level `result_status` is one of `ok`, `empty`, `partial`, `blocked`,
`quota_exhausted`, `policy_denied`. `partial` means some rows were invalid but
valid candidates remain (or all rows were invalid; inspect `invalid_rows`).

Website normalization: scheme and host lowercased, `https://` added when no
scheme is present (a hint, not a verification), default ports and fragments
removed, `utm_*` and common click IDs removed, meaningful paths and query
parameters preserved.

## Edge semantics

| Case | Behavior |
| --- | --- |
| Valid rows and no errors | `ok` |
| No records | `empty`, exit `0` |
| Some invalid rows | valid rows kept; `invalid_rows` lists row number and reason; `partial` |
| Source blocked / quota / policy denied | explicit status, no candidates, exit `3` |
| No website value | `website_url: null`, `result_status: not_discovered` — **not proof the business has no website** |
| Unusable website value | `website_url: null`, `result_status: invalid_website` |
| Exact duplicate record | first kept; later rows in `duplicates_removed` |
| Similar name, different website | both kept; identities are not merged |
| Ambiguous identity | out of scope; never silently merged |
| Formula-like seed text | literal string, not executed |

## Verification

```powershell
python -m pytest spikes/m0/discovery/tests -q
```

Covers the v1 field contract, query echo/mismatch, URL normalization, missing
and invalid websites, empty results, blocked/quota/policy outcomes, malformed
rows, exact duplicates versus similar names, seed provenance, capture-time
defaulting, formula-like text, CSV header validation, CLI stdout/exit codes and
determinism.

Live-source tests: **NOT RUN** by design. This spike makes no network requests;
enabling any real source needs the owner-approved policy review in
`SOURCE_COMPARISON.md`.

## Limitations

- Synthetic fixtures only; real coverage, quotas, latency and field quality are
  unmeasured.
- Scheme inference and tracking-parameter removal are heuristics on hints, not
  verified identities.
- No identity resolution, cross-source deduplication, persistence, retries,
  pagination or rate control.
- `candidate_id` is stable only for the same source + record key; it is not a
  company identifier.
- The source comparison is a documentation review, not an approved source
  decision (see `SOURCE_COMPARISON.md` and open decisions O-02/O-03).

## Rollback

The spike is isolated to this directory and the ticket. Revert the branch
commit; there are no migrations, credentials, shared files or external effects.

Historical IDs in this README refer to retired records only. See [M0 feasibility](../../../docs/M0_FEASIBILITY.md) for the surviving contract and outstanding gates.
