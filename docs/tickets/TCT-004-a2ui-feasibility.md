# TCT-004 — Test optional A2UI with an isolated fixture comparison

- Milestone: M0
- Track: Optional / feasibility-gated
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-002](TCT-002-discovery-ux-prototype.md)
- Suggested parallel partner: [TCT-003](TCT-003-seeded-discovery.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Render a synthetic research plan and comparison using a minimal catalog, mocked model responses and pinned candidate SDK/renderer in isolation; compare static fallback.

## Write boundary

- `prototypes/a2ui/**`
- `docs/feasibility/a2ui-report.md`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Optional experiment is not a production or core release dependency.

## Acceptance and verification

- [ ] Measure schema/semantic validity, references, invalid components/events, stale/replay, keyboard, latency/bundle/RAM; actual OpenAI/Ollama only if authorized and record NOT RUN. Decide feasible/defer with evidence. No production dependency.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [17_GENERATIVE_UI.md](../17_GENERATIVE_UI.md), [11_EVALUATION.md](../11_EVALUATION.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
