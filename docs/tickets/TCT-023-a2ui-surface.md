# TCT-023 — Render optional validated research plan and comparison via A2UI

- Milestone: M5
- Track: Optional / feasibility-gated
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-004](TCT-004-a2ui-feasibility.md), [TCT-021](TCT-021-contextual-assistant.md)
- Suggested parallel partner: [TCT-024](TCT-024-evaluation.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

If feasibility accepted, use approved catalog and validated surface/event transport for scoped plan and comparison; fixed React remains usable.

## Write boundary

- `src/vsph_leads/features/generative_ui/**`
- `frontend/src/features/generative-ui/**`
- `tests/features/generative-ui/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Requires affirmative TCT-004 decision and approved versions; optional, can defer; shared dependency changes serialized with TCT-022 or separate window.

## Acceptance and verification

- [ ] Catalog/schema/semantic refs, malicious/oversized/stale/replay, confirmation server-side, failure fallback, keyboard, local model limitations and measured latency/RAM/cost; no generated domain truth.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [17_GENERATIVE_UI.md](../17_GENERATIVE_UI.md), [12_SECURITY.md](../12_SECURITY.md), [11_EVALUATION.md](../11_EVALUATION.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
