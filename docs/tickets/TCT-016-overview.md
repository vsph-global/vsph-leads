# TCT-016 — Show actionable local research dashboard

- Milestone: M5
- Track: Core
- Status: IN_REVIEW (draft; integration and verification pending)
- Owner: @ThunderKhan
- Branch: `tct/TCT-016-overview`
- Base: `1e296ca0d2a03219cbb2c1b3de679c870f123f6f`
- Blocked by: [TCT-011](TCT-011-durable-run.md), [TCT-012](TCT-012-stored-search-compare.md)
- Suggested parallel partner: [TCT-015](TCT-015-qualification.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Overview displays actual discovered/audited/active-run metrics, stage/failure counts, recent records and next actions using existing read services.

## Write boundary

- `src/vsph_leads/features/overview/**`
- `frontend/src/features/overview/**`
- `tests/features/overview/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Read-only; no dependency on concurrent qualification or speculative metrics.

## Acceptance and verification

- [ ] Counts reconcile with scoped distinct records, empty/partial/error and unavailable states; recent leads link to detail; no inference or fake metric. Qualification/review metrics appear only once existing contracts provide them; final integrated journey checks them.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Feature-local draft authored through the GitHub connector. Actual flat paths: `src/vsph_leads/overview/**`, `frontend/src/overview/**`, `tests/features/overview/**`, and this ticket. PR #23 and PR #22 are merged; upstream/fork main were identical at the recorded base. TCT-014 retains the shared-write slot. No shared registrations changed. See [feature handoff](../../src/vsph_leads/overview/README.md) for metric definitions and integration work.

- Repository baseline and prerequisites: PASS (remote comparison and PR metadata).
- Local Windows worktree, dependency checks, actual SQLite test suite, typecheck, build, browser screenshots and visual review: NOT RUN; local filesystem unavailable and direct Git clone blocked in this environment.
- Production router/shell and exact run navigation: BLOCKED pending serialized shared integration. No acceptance checkbox is checked, and no human acceptance or demo readiness is claimed. No automatic merge.


### Limited connector-only verification

- Executable draft revision: `2f1f6b662251dfd04bddc6ee16637969d09288a8` (isolated checks of unchanged API, service and contract blobs only).
- PASS — exact-blob strict TypeScript API compilation and 10 isolated validator/arithmetic checks; exact-blob Python SQL and contract execution against a schema-shaped in-memory SQLite fixture, 6 assertion groups. Not the repository regression suite or real migration verification.
- PASS — remote write-boundary inspection; initial changed-file whitespace scan. Minor feature-local semantic/focus corrections made after static self-review.
- NOT RUN — locked project install, actual migration-backed pytest, full typecheck/build, integration/browser, visual and Windows verification. Required integration is still BLOCKED by the shared-write slot. See feature README for exact commands and synthetic demo steps. Acceptance remains pending.
