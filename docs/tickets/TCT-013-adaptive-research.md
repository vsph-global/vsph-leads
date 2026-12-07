# TCT-013 — Run one bounded model-assisted company investigation

- Milestone: M3
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-010](TCT-010-provider-settings.md), [TCT-011](TCT-011-durable-run.md)
- Suggested parallel partner: [TCT-014](TCT-014-contact-research.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Use chosen provider within durable job handler to investigate one company from scoped evidence, produce typed assessment and inspect trace/stop reason.

## Write boundary

- `src/vsph_leads/features/adaptive_research/**`
- `frontend/src/features/adaptive-research/**`
- `tests/features/adaptive-research/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Reuse TCT-011 durable checkpoint/usage/result contract; no shared migration; if missing, coordinate compatibility before start, not private parallel schema.

## Acceptance and verification

- [ ] Typed tool policy, reserve/persist/execute/commit, evidence ownership, unknowns, no-progress/limits/cancel, repair bound, malformed/injected output, ambiguous usage, recovery; mocked OpenAI/Ollama; deterministic comparator.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [09_HARNESS.md](../09_HARNESS.md), [12_SECURITY.md](../12_SECURITY.md), [11_EVALUATION.md](../11_EVALUATION.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
