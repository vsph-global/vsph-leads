# TCT-011 — Start and recover one deterministic audit run

- Milestone: M3
- Track: Core
- Status: DONE
- Owner: @hardik0924
- Branch: `tct/TCT-011-durable-run`
- Base: `cd0c991` (`TCT-012` merged)
- Blocked by: [TCT-007](TCT-007-http-audit.md), [TCT-008](TCT-008-skill-draft.md) — merged and accepted
- Suggested parallel partner: [TCT-012](TCT-012-stored-search-compare.md)
- Shared-file writer: Used for `0005` migration, `db.py`, `app.py`, `cli.py`, `CompanyProfile.tsx` and revision assertions in two existing test files; exact paths below.

## Outcome

Save/reopen a minimal reusable campaign draft, confirm validated draft, enqueue durable single audit job, execute with independent worker, expose persisted real SSE/run monitor, cancel and recover after interruption.

## Write boundary

- `src/vsph_leads/durable_run/**` (proposed `features/` path flattened to the actual package layout)
- `frontend/src/durable-run/**`
- `tests/features/durable-run/**`
- `migrations/versions/0005_durable_run.py`
- Integration edits required for this outcome: `src/vsph_leads/db.py` (revision + WAL), `src/vsph_leads/app.py` (state + router), `src/vsph_leads/cli.py` (`run-worker`), `frontend/src/company-profile/CompanyProfile.tsx` (Audit-section host), `tests/features/discovery/test_seed_recovery.py` and `tests/features/http-audit/test_http_audit_service.py` (revision assertions). All other feature paths unchanged.
- No destructive migration; additive tables only. No CSS or manifest edits.

## Acceptance and verification

- [x] Persist and reload campaign draft without starting; immutable config/version/budgets; idempotent start and writes, leases/fencing, intent/checkpoints, stop reason, reconnect replay, partial/cancel/recover and browser-close tests; no fake progress. Publish reusable job-handler/event/result/checkpoint and budget seam.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [09_HARNESS.md](../09_HARNESS.md), [04_TRD.md](../04_TRD.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implementation and technical verification complete on Windows; owner review accepted the recorded scope and evidence, so this record is DONE pending merge. No model call, live source, paid action, external request, deployment or outreach is introduced by the feature.

### Scope delivered

- `run_drafts`, `runs`, `jobs` and append-only `run_events` (migration `0005`, `UNIQUE(run_id)` per job, `UNIQUE(run_id, sequence)` per event). Drafts freeze `RunConfig` (handler, skill version, target, fixture, request limit, budget); nothing rewrites them after insert.
- Deterministic IDs: draft from the canonical body, `run_id = uuid5(draft_id, request_id)`, `job_id = uuid5(run_id)`. Repeated saves and starts return the existing rows; a retried start returns its run before re-checking eligibility.
- Independent `vsph-leads run-worker` leases with `BEGIN IMMEDIATE`, owns a lease expiry and fencing token, records intent/result checkpoints, writes ordered events and maps `completed→completed`, `partial→partial`, `blocked/error→failed`. Expired leases become `recoverable` and the next lease increments attempt/fencing and replays from the persisted checkpoint; a stale worker cannot write.
- `GET /api/durable/runs/{id}/events` streams only persisted events, replays from `?after=` or `Last-Event-ID`, ends with an `end` event for terminal runs and bounds a live stream to 30 s so EventSource reconnects. Cancel is cooperative; terminal states are immutable.
- Audit-section UI saves/reopens drafts, requires explicit confirmation before start, shows queued/recoverable/cancel states honestly, monitors persisted events only, stops a run, and replays events after browser close. Reuses `preview()` validation and the frozen synthetic audit config; no live access.
- Reusable seam documented in `src/vsph_leads/durable_run/README.md`: `JobHandler`, `JobContext`, `Checkpoint`, `JobResult`, `BudgetLimits`/`BudgetUsage` and event/run read models. Only `synthetic_http_audit_v1` is registered.

### Tested revision and environment

Code revision `4e9e5a5` on `tct/TCT-011-durable-run` from base `cd0c991`. Windows, Python 3.12.3 in the project-local `.venv` (`pip install -e ".[test]"`), Node v22.14.0, npm 10.9.2, Playwright Chromium headless shell installed. Subsequent ticket commits are documentation only.

- `python -m pytest tests/features/durable-run -q` — PASS, 13 passed. Covers frozen/reusable draft with no run, ineligible drafts, idempotent start, queued-only state with only `RUN_QUEUED`, persisted SSE replay/`after`/`Last-Event-ID`, worker execution and ordered terminal events, one audit row for a crashed-then-recovered lease with fencing rejection, partial/failed mapping, cooperative pre-execution cancel, budget bounds, migration/WAL/foreign-key checks, and a real loopback browser flow.
- `python -m pytest -q` — PASS, 107 passed, 1 skipped (pre-existing TCT-009 symlink test unavailable on this Windows host), 1 non-blocking Starlette/AnyIO deprecation warning, 141.94 s.
- Browser test runs the worker as a separate subprocess, asserts no audit exists while the run is only queued, then completed events plus exactly one audit, a second run cancelled with `cancelled_by_user`, browser-close/reopen event replay, no horizontal overflow at 390 px, no external request, no page error and no POST outside `/api/durable/`.
- `npm run typecheck` and `npm run build` — PASS (268.93 kB JS, 80.54 kB gzip).
- `git diff --check` — PASS. Actual diff is limited to the paths listed above.

### Limitations

- Synthetic fixture targets only; `RunConfig` rejects other companies, fixtures and skills. One job per run, no multi-step adaptive agent.
- There is no manual requeue API. A `recoverable` job is retried only when a worker reconciles an expired lease, and queued work needs a running worker.
- SSE is a bounded local stream over persisted rows, not a push broker; EventSource reconnects with `after`/`Last-Event-ID` and terminal runs stop streaming.
- The TCT-008 registry still reports the durable-run capability as unavailable (`RUN` in `skill_draft/registry.py`, `available=False` with a TCT-011 reason). It was left untouched per the approved scope; TCT-013/TCT-018 must reconcile that advertised capability with this implementation.
- The browser test writes a screenshot to the pytest temporary directory; it was not visually reviewed. Untracked `.venv/` and `src/vsph_leads.egg-info/` are local install artifacts and are not committed. No independent peer review is claimed.

## Owner acceptance — 2026-12-08

@hardik0924 reviewed the recorded implementation, verification and limitations and explicitly directed this ticket to DONE on 2026-12-08. Tested executable revision: `4e9e5a5`; later commits are documentation only. The implementation branch is published for the single integration PR; merge remains the owner's action. This is owner acceptance, not an independent peer review.

