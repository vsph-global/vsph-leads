# TCT-008 — Select a research skill and preview its effective plan

- Milestone: M2
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-003](TCT-003-seeded-discovery.md), [TCT-006](TCT-006-company-profile.md)
- Suggested parallel partner: [TCT-007](TCT-007-http-audit.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Render the skill launcher and configure typed targeting/source/provider/limits with deterministic validation and preview; unavailable capabilities explain why.

## Write boundary

- `src/vsph_leads/features/skill_draft/**`
- `frontend/src/features/skill-draft/**`
- `tests/features/skill-draft/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No duplicate run engine, no shared migration; reuse existing configuration contracts.

## Acceptance and verification

- [ ] Registry version/typed schema; invalid or unavailable inputs denied; read-only preview no inference or execution; explicit start disabled until run service is available; frozen draft DTO fixture shared with worker.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [15_SKILLS.md](../15_SKILLS.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [04_TRD.md](../04_TRD.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
