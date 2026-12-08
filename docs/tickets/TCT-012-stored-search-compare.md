# TCT-012 — Refine and compare stored intelligence without inference

- Milestone: M3
- Track: Core
- Status: DONE
- Owner: @hardik0924
- Branch: `tct/TCT-012-stored-search-compare`
- Base: `3dbff55` (`TCT-008` merged)
- Blocked by: [TCT-006](TCT-006-company-profile.md), [TCT-007](TCT-007-http-audit.md) — merged and accepted
- Suggested parallel partner: [TCT-011](TCT-011-durable-run.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Filter/paginate/sort stored businesses by available facets, select multiple and compare evidence/health side by side; retain context.

## Write boundary

- `src/vsph_leads/search_compare/**` (proposed path flattened to match the actual package layout)
- `frontend/src/search-compare/**`
- `tests/features/search-compare/**`
- Integration edits required for this outcome: `src/vsph_leads/app.py` (state + router include), `frontend/src/discovery/Discover.tsx` and `frontend/src/styles.css` (results/controls/comparison host), `tests/test_browser.py` (existing failure-path route now targets `/api/search`). All other feature paths unchanged.
- No shared migration, manifest or contract edits. No new schema.

## Acceptance and verification

- [x] Stable pagination, scope/as-of, unknown not zero, actual counts, comparison with missing data, selection/back and keyboard; no model, network or writes.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md), [15_SKILLS.md](../15_SKILLS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implementation and technical verification complete on Windows; human review and owner acceptance recorded below, so this record is DONE. No model call, live source, external request or write is introduced by the feature.

### Scope delivered

- Read-only `SearchCompareService` (`src/vsph_leads/search_compare/`) consumes accepted read models: `DiscoveryService.get` for identity/website resolution and `AuditService.history(..., 1, 0)` for latest audit and eligibility. No schema, migration or write path.
- `GET /api/search` filters by free text plus stored industry/city/region/country and website status, sorts by name/city/industry/country with a stable ID tiebreak and nulls last, returns actual total, global facet counts, echoed scope and `as_of`. `GET /api/search/compare?ids=` accepts 2–5 unique stored IDs, lists unknown IDs in `missing`, and reports `latest_audit: null` rather than zero health.
- React controls, per-row selection (max 5), comparison grid and session-scoped retention of filters/selection; opening a profile and Back preserve context. Unknown/unaudited values render as unknown, never zero. Existing discovery, profile and audit flows are unchanged; results now read the new read-only endpoint.

### Tested revision and environment

Code revision `d9194de452d5c30c1f61b50e941f286e1c034f07` on `tct/TCT-012-stored-search-compare` from base `3dbff55`. Windows, Python 3.12.3 in a project-local `.venv` installed from `pyproject.toml` (`pip install -e ".[test]"`), Node v22.14.0, npm 10.9.2, Playwright Chromium headless shell 143.0.7499.4.

- `python -m pytest tests/features/search-compare -q` — PASS, 5 passed. Covers filters/facets/sort/stability, invalid bounds/params, audited vs never-audited comparison, missing and duplicate IDs, recorded-source ambiguity preservation, read-only SQLite counts, restart, and a real loopback browser flow.
- `python -m pytest -q` — PASS, 69 passed, 0 failed, 0 skipped, 1 non-blocking Starlette/AnyIO deprecation warning, 71.86 s. Includes all prior application, feature and browser regressions.
- `npm ci` (21 packages), `npm run typecheck`, `npm run build` — PASS; production bundle built (242.32 kB JS, 74.01 kB gzip). Browser test asserts no POST, no external request and no page error during search/compare, keyboard selection, Back/reload retention and no horizontal overflow at 390 px.
- `git diff --check` — PASS. Actual diff is limited to the paths listed above.

### Limitations

- Facets cover stored company columns and website status. Identity resolution is derived and audit status lives in audit JSON, so neither is offered as a facet; adding them would require duplicating derived logic or a JSON/join query, not done here.
- Latest-audit reads are bounded per page (25) and per comparison (5); this is an intentional local-SQLite N+1 reuse of accepted seams, not a new indexed projection.
- Comparison requires 2–5 stored IDs; removing below two shows a prompt instead of fetching. Unknown IDs remain listed as missing.
- Screenshots are generated in the pytest temporary directory and were not visually reviewed. No live crawling, model call, paid action, deployment or outreach occurred. Untracked `.venv/` and `src/vsph_leads.egg-info/` are local install artifacts and are not committed.

## Owner acceptance — 2026-12-08

@hardik0924 completed human review and accepted the implementation and recorded verification on 2026-12-08, explicitly directing this ticket to DONE. Tested executable revision: `d9194de452d5c30c1f61b50e941f286e1c034f07`; the subsequent commits are documentation only. The single implementation PR is published/pushed for integration; merge remains the owner's action. No independent peer review is claimed beyond this owner review.

## Post-acceptance upstream sync — 2026-12-08

After acceptance, `origin/main` advanced to `1fe744e` (TCT-009 browser audit, #21). Merged into this branch at `f1737f8`; the only conflict was `src/vsph_leads/app.py`, resolved by keeping both services/registrations. No TCT-012 source or contract logic changed. Fresh checks at the merge revision: `npm run build` PASS (254.73 kB JS) and `pytest -q` PASS, 94 passed, 1 skipped (pre-existing TCT-009 symlink test unavailable on this Windows host), 1 warning. No new external effects.
