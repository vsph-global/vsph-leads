# TCT-016 — Show actionable local research dashboard

- Milestone: M5
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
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

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
