# TCT-006 — Inspect a stored company and its provenance

- Milestone: M1
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-003](TCT-003-seeded-discovery.md)
- Suggested parallel partner: [TCT-005](TCT-005-source-discovery.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Open selected stored company in contextual detail with identity, official site status, source evidence and history; preserve search/scroll and deep-link by ID.

## Write boundary

- `src/vsph_leads/features/company_profile/**`
- `frontend/src/features/company-profile/**`
- `tests/features/company-profile/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Read existing identity/evidence only; no migrations or changes to source discovery.

## Acceptance and verification

- [ ] Seed fixture from TCT-003 renders; invalid/missing/cross-entity IDs; no new inference or fetch; unknowns visible; keyboard focus and back restore; read-only DTO contract.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
