# TCT-021 — Explain stored evidence and draft a research plan in optional chat

- Milestone: M5
- Track: Optional / feasibility-gated
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-010](TCT-010-provider-settings.md), [TCT-012](TCT-012-stored-search-compare.md), [TCT-018](TCT-018-campaign-journey.md)
- Suggested parallel partner: [TCT-022](TCT-022-local-operations.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Optional context-aware assistant with scoped selected company/run/collection, bounded explanation, comparison and draft through same preflight; conventional fallback.

## Write boundary

- `src/vsph_leads/features/assistant/**`
- `frontend/src/features/assistant/**`
- `tests/features/assistant/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Ephemeral session first; no migration or new provider unless separately approved.

## Acceptance and verification

- [ ] Context switch/cross-company refs, injection, ambiguity, stale evidence, provider failure, local-only, metered generation, no hidden execution or approvals; assistant disabled works.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [18_CONVERSATION.md](../18_CONVERSATION.md), [15_SKILLS.md](../15_SKILLS.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
