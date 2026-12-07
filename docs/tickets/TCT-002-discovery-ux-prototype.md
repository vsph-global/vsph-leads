# TCT-002 — Validate discovery-first interaction with a fixture prototype

- Milestone: M0
- Track: Fixture-only design
- Status: OPEN
- Owner: Unassigned
- Blocked by: None (after planning PR merges and scope is accepted)
- Suggested parallel partner: [TCT-001](TCT-001-m0-integration.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Demonstrate Overview, skill chips, stored-vs-new search, result cards, contextual tabs, comparison and optional chat entry with synthetic data in an isolated prototype.

## Write boundary

- `prototypes/discovery/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No production scaffold, real model calls or shared dependency manifests.

## Acceptance and verification

- [ ] Keyboard and narrow viewport; preserve query/selection/back; empty/partial/blocked/unknown; no fake progress; user can complete a fixture journey without AI. Record owner feedback and agreed route/interaction choices.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [15_SKILLS.md](../15_SKILLS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
