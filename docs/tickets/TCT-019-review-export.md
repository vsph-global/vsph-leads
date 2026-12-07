# TCT-019 — Export selected sourced opportunities safely

- Milestone: M5
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-017](TCT-017-review-collections.md)
- Suggested parallel partner: [TCT-020](TCT-020-knowledge-versioning.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Preview filtered/selected CSV/JSON, confirm public-contact inclusion, export with stable IDs, review state and evidence references; same CLI/API selection rules.

## Write boundary

- `src/vsph_leads/features/review_export/**`
- `frontend/src/features/review-export/**`
- `tests/features/review-export/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Read-only export services; no parallel migration.

## Acceptance and verification

- [ ] Exact selection/order/count, formula injection, bounds, privacy, unknowns, no secrets, approval vs unreviewed distinguishable; empty/error cases, no inference.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md), [02_MVP.md](../02_MVP.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
