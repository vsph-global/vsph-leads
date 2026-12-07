# TCT-012 — Refine and compare stored intelligence without inference

- Milestone: M3
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-006](TCT-006-company-profile.md), [TCT-007](TCT-007-http-audit.md)
- Suggested parallel partner: [TCT-011](TCT-011-durable-run.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Filter/paginate/sort stored businesses by available facets, select multiple and compare evidence/health side by side; retain context.

## Write boundary

- `src/vsph_leads/features/search_compare/**`
- `frontend/src/features/search-compare/**`
- `tests/features/search-compare/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use read models already delivered; no new schema; qualification dimensions added when available via compatible DTO extension.

## Acceptance and verification

- [ ] Stable pagination, scope/as-of, unknown not zero, actual counts, comparison with missing data, selection/back and keyboard; no model, network or writes.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md), [15_SKILLS.md](../15_SKILLS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
