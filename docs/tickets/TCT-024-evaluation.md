# TCT-024 — Evaluate end-to-end research and operator workflow

- Milestone: M6
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-018](TCT-018-campaign-journey.md), [TCT-019](TCT-019-review-export.md), [TCT-020](TCT-020-knowledge-versioning.md)
- Suggested parallel partner: [TCT-023](TCT-023-a2ui-surface.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Run baseline versus agent on labeled held-out synthetic/authorized samples and show quality results/limitations in evaluation view or report.

## Write boundary

- `src/vsph_leads/features/evaluation/**`
- `frontend/src/features/evaluation/**`
- `tests/features/evaluation/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No rubric tuning on held-out labels; read-only evaluation and isolated fixtures; no real data in Git.

## Acceptance and verification

- [ ] Precision/coverage, evidence/reference accuracy, contact unknown handling, false positives, cost/time/RAM and failure recovery; keyboard/responsive complete journey; actual vs NOT RUN, no invented pass. Test optional features only if selected.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [11_EVALUATION.md](../11_EVALUATION.md), [02_MVP.md](../02_MVP.md), [06_design.md](../06_design.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).

## Consolidated remediation candidate

See [remediation handoff](../../tests/features/evaluation/REMEDIATION.md). The original baseline findings remain unchanged. Candidate application changes are authorized for this dedicated branch only. Acceptance remains OPEN; EV-006 and EV-007 are unresolved and new runtime verification is NOT RUN.
