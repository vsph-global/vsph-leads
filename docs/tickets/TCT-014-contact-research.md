# TCT-014 — Find public business contact evidence and display uncertainty

- Milestone: M4
- Track: Core
- Status: DONE
- Owner: @hardik0924
- Branch: `tct/TCT-014-contact-research`
- Base: `6d5198e` (`TCT-011` merged)
- Blocked by: [TCT-005](TCT-005-source-discovery.md), [TCT-007](TCT-007-http-audit.md), [TCT-011](TCT-011-durable-run.md) — merged
- Suggested parallel partner: [TCT-013](TCT-013-adaptive-research.md) — not startable yet (TCT-010 provider settings open); no seam contention with TCT-014.
- Shared-file writer: Additive migration `0006`, `db.py` revision, `app.py` registration; `contact_research` feature paths are exclusive to this ticket. All other feature paths read-only.

## Outcome

Run bounded public contact research for resolved company, persist supported channels/roles and provenance, view contacts tab and unknowns.

## Write boundary

- `src/vsph_leads/features/contact_research/**`
- `frontend/src/features/contact-research/**`
- `tests/features/contact-research/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Reuse guarded fetch and durable run interface; contact schema changes exclusively in this slot.

## Acceptance and verification

- [x] No guessed emails, private data or outreach; role/source relevance, attribution, duplicates, unsupported/ambiguous omitted, source access limits, privacy/retention; fixture replay.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.
- [x] Browser Contacts flow test (save → start → monitor → stop → replay, no external request, no private/named data, 390 px and 1440 px) — written and passing.
- [x] `python -m pytest -q` — PASS, 116 passed, 1 skipped (includes the 9 new contact-research tests: 8 backend + 1 browser).
- [x] `npm run typecheck` and `npm run build` — PASS (~286 kB JS / ~83 kB gzip).
- [x] `git diff --check` — PASS. Diff limited to the ticket write boundary plus coordinated edits.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [07_DISCOVERY.md](../07_DISCOVERY.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Owner: @hardik0924. Branch `tct/TCT-014-contact-research` from `6d5198e`. Synced with upstream main via merge (includes TCT-010 provider settings; resolved `app.py` state registration for both contact research and provider settings). Tested executable revision: `065d756` (merge head). Backend + frontend implemented and verified on Windows; owner acceptance recorded, this record is DONE pending merge. No model call, live source, paid action, external request, deployment or outreach is introduced by the feature. All data is synthetic fixture replay.

### Scope delivered

- `src/vsph_leads/contact_research/**`: conservative M0 034 extractor (`extract()`), synthetic fixtures, `ContactService` (idempotent persist/dedupe/newest-wins/current view), `ContactJobHandler` implementing the TCT-011 `JobHandler` protocol, read-only `GET /api/companies/{id}/contacts`.
- Additive migration `0006_contact_research`: `contact_runs`, `contacts` (deduped by `company_id/kind/normalized_value`), `contact_unknowns`; `db.py` revision `0006_contact_research`; `app.py` registration.
- Durable seam generalized: `RunConfig`/`JobResult`/`Checkpoint` are discriminated unions (audit unchanged, contact added); worker dispatches by `handler` through a registry; `BudgetLimits.http_requests` raised to 500 for contact page limits.
- `skill_draft/registry.py`: `durable_run` and contact fixture marked available; live source/model still unavailable.
- Frontend `frontend/src/contact-research/`: strict typed API + `ContactSection`; Contacts tab added to `CompanyProfile`; save/reopen draft, explicit confirmation, start, persisted event monitor, stop, reconnect/close replay; supported contacts + explicit unknowns, no guessed/private data.
- Tests: 8 backend + 1 browser loopback test (worker subprocess).

### Tested revision and environment

Revision `065d756` on `tct/TCT-014-contact-research` (merge head, synced with upstream main including TCT-010). Windows, Python 3.12.3 (project `.venv`), Node v22.14.0, Playwright Chromium headless shell installed.

- `python -m pytest tests/features/contact-research -q` — PASS, 9 passed.
- `python -m pytest -q` — PASS, 148 passed, 1 skipped (full suite includes TCT-010 provider-settings tests).
- `npm run typecheck` and `npm run build` — PASS (~295 kB JS / ~86 kB gzip).
- `git diff --check` — PASS. Diff limited to the ticket write boundary plus coordinated edits to `db.py`, `app.py`, `skill_draft/registry.py`, durable-run contracts/jobs/service/store/worker, two revision-assertion tests, the skill-draft fixture, and `CompanyProfile.tsx`.

### Limitations

- Synthetic fixture targets only (Aster Forge); one job per run; contact research is bounded fixture replay, not live fetch or outreach.
- No manual requeue API; a `recoverable` job is retried only when a worker reconciles an expired lease.
- Contact `GET /api/companies/{id}/contacts` is read-only; execution goes through the durable run endpoints.
- Retention is synthetic only (`O-07` retention policy still unapproved); unknown is not proof that contacts do not exist.
- No independent peer review claimed; owner acceptance is recorded in the ticket.
