# TCT-024 — Evaluate end-to-end research and operator workflow

- Milestone: M6
- Track: Core
- Status: DONE (on merge; owner-directed administrative closure)
- Owner: @ThunderKhan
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

Owner: @ThunderKhan. Branch: `tct/TCT-024-remediation`. Base: `82e3914b25cfe9ba5ceacffa1d5ae14d2dcb67ae`. See [workflow](README.md).

## Consolidated remediation candidate

See [remediation handoff](../../tests/features/evaluation/REMEDIATION.md). The original baseline findings remain unchanged. Candidate application changes are authorized for this dedicated branch only. The owner explicitly directed administrative closure on 2026-12-12 after review submission. DONE (on merge) records that decision, not full technical acceptance. EV-006 and EV-007 remain outstanding.

## Windows remediation verification (2026-12-11)

Owner-executed `verify-remediation.ps1` at `5006ef8f54b96503dfe533959b3d43c41a2ff146`: 170 focused tests passed; full regression 408 passed, 1 skipped (Windows symlink unavailable), 0 failures; 1 Chromium operator test passed; evaluation arithmetic 4 passed; B0/A1 replay and defect probes exited 0; M0 discovery/runtime/website/contacts 20/15/20/25 passed. Locked dependencies, TypeScript, build, syntax and diff checks passed. Counts overlap; full regression was classified PARTIAL due to the skip. The prior unverified-candidate handoff is historical, not the latest command status. This status-only update does not change executable source. The original report is preserved.

Core remediation is submitted for review; independent held-out corpus (EV-006), coordinated active restore (EV-007; unsafe in-place restore disabled), and remaining manual acceptance remain open. These technical gates are not waived by administrative closure. Original acceptance checkboxes and measured evidence remain unchanged. No independent review, merge or production approval asserted. TCT-025 remains gated pending required evidence and applicable acceptance.
