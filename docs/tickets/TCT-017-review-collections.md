# TCT-017 — Save and review qualified leads with audit history

- Milestone: M4
- Track: Core
- Milestone: M4
- Track: Core
- Status: DONE
- Owner: @hardik0924
- Branch: `tct/TCT-017-review-collections`
- Base: `a1897d5` (TCT-010 through TCT-015 merged; TCT-015 blocker cleared)
- Blocked by: [TCT-015](TCT-015-qualification.md) — merged
- Suggested parallel partner: [TCT-018](TCT-018-campaign-journey.md)
- Shared-file writer: Additive migration `0008`, `db.py` revision, `app.py` registration; `review_collections` feature paths are exclusive to this ticket. All other feature paths read-only.

## Outcome

Save/unsave membership, approve/reject/defer with reason, and view review queue/history from Discover or Collections.

## Write boundary

- `src/vsph_leads/review_collections/**`
- `frontend/src/review-collections/**`
- `tests/features/review-collections/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Own collection/review persistence and shared migrations this slot; no export or outreach.

## Acceptance and verification

- [x] Idempotent membership; human review separate from classification and evidence; stale/duplicate actions denied or reconciled; persist across restart; accessible controls, no inference.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [06_design.md](../06_design.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Owner: @hardik0924. Branch `tct/TCT-017-review-collections` from `a1897d5`. Tested executable revision: merge head after `git pull --ff-only origin main` (main at `a1897d5`, TCT-010 through TCT-015 merged). Implementation and verification complete on Windows; owner acceptance recorded, this record is DONE pending merge. No model call, live source, paid action, external request, deployment or outreach is introduced by the feature. All data is synthetic.

### Scope delivered

- `src/vsph_leads/review_collections/`: `ReviewService` (idempotent save_review, get_review current, list_reviews queue), `ReviewRequest`/`ReviewRead`/`ReviewPage` contracts, `GET /api/companies/{id}/opportunity` (deterministic opportunity id), `POST /api/companies/{id}/opportunities/{oid}/review`, `GET .../review` (current), `GET .../reviews` (queue).
- Additive migration `0008_review_collections`: `opportunity_reviews(id, opportunity_id, company_id FK, disposition, reason, operator, created_at)`; indexes on company/time and company/opportunity/time. `db.py` revision `0008_review_collections`; `app.py` registration.
- Human review is separate from classification/evidence: reviews never change `opportunity_assessments` outcome/review_state. Reason required for approved/rejected/deferred. Unknown company/opportunity → 404; missing reason → 409; duplicate same disposition/reason/operator → idempotent no-op returning existing row; different disposition appends history.
- Frontend `frontend/src/review-collections/`: strict typed `api.ts` + `ReviewSection`; Review tab added to `CompanyProfile`; review queue, current review, save/unsave/approve/reject/defer with reason, history; no machine inference.
- Tests: 7 backend + 1 browser loopback (record review → reopen → verify persistence, no external requests).

### Tested revision and environment

Windows, Python 3.12.3 (project `.venv`), Node v22.14.0, Playwright Chromium headless shell installed.

- `python -m pytest tests/features/review-collections -q` — PASS, 8 passed (7 backend + 1 browser).
- `python -m pytest -q` — PASS, 241 passed, 1 skipped (full suite).
- `npm run typecheck` and `npm run build` — PASS (~331 kB JS / ~94 kB gzip).
- `git diff --check` — PASS. Diff limited to the ticket write boundary plus coordinated edits to `db.py`, `app.py`, and `CompanyProfile.tsx`.

### Limitations

- Reviews surface via the CompanyProfile Review tab; integration into Discover/Collections company cards is not built yet (ticket names those surfaces but they don't exist in this slice) — noted as a follow-up.
- One deterministic opportunity (`website-modernization`) per company; review targets that opportunity.
- Reviews record an operator label; they do not run outreach, export, or change qualification.
- No independent peer review claimed; owner acceptance is recorded in the ticket.
