# TCT-004 — Test optional A2UI with an isolated fixture comparison

- Milestone: M0
- Track: Optional / feasibility-gated
- Status: DONE (on merge; coordinator acceptance recorded; isolated feasibility only)
- Owner: @ThunderKhan
- Branch: `tct/TCT-004-a2ui-feasibility`
- Base: `15fa8de3a3527906f7ef77348000b96741ac5678`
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

- [x] Measure schema/semantic validity, references, invalid components/events, stale/replay, keyboard, latency/bundle/RAM; actual OpenAI/Ollama only if authorized and record NOT RUN. Decide feasible/defer with evidence. No production dependency.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in this single implementation PR's ticket/report (submission pending human action if connector cannot open PR).

Read [workflow](README.md), [parallel rules](PARALLEL.md), [17_GENERATIVE_UI.md](../17_GENERATIVE_UI.md), [11_EVALUATION.md](../11_EVALUATION.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

TCT-002 accepted and merged in PR #14. Isolated candidate renderer, Python SDK probe, semantic gate, host-owned draft confirmation and static fallback implemented. See [feasibility report](../feasibility/a2ui-report.md) and [Windows reproduction](../../prototypes/a2ui/README.md).

- Tested source revision: `ba97c47072157daffc4c3073aaef22f402a9477e`; exact tested file blobs recorded in report.
- PASS: Node syntax checks, 32 semantic/authorization checks, loopback API checks including 14 fallback combinations, reduced gate benchmark.
- Initial Linux registry/install blockers superseded by developer-provided Windows transcripts (2026-12-08): clean HEAD `09ae090216ac4a7cfd0d73a01e43508ce61e14ec`, official Python SDK 0.13.0 validates both fixtures, React renderer 0.17.0 works in scripted browser workflows, build and 32 gate checks plus loopback API regressions PASS before/after local Vite 6.4.6 patch. Windows gate timing, Node peak RSS and bundle size recorded in report. Final tested tree includes Vite pin and generated lockfile, published at `1fbfe32fa16a3787820301c97f4f5d9795fa6aaa`; remote HEAD and structural lockfile consistency verified.
- Security: Vite audit entries cleared; four high entries remain on Zod 3.25.76 dependency chain. No compatible patched A2UI version demonstrated. Fixture-only risk acceptance explicitly granted by coordinator for final tested revision below. NOT RUN: actual provider inference, full browser render latency/peak RAM, manual accessibility review, independent review. Clean lockfile reproduction subsequently passed.
- Recommendation: conditional technical feasibility; defer production integration pending dependency remediation and additional evaluation. No TCT-023 authorization, production dependencies or research execution.
- Final combined tested revision: `6c9f799a0b689799156ca106e51843f410ceaa12`; remote matched, includes upstream `f71e839e6eb89eacaf21266f8e814bd94f53a378`, zero behind, 20 scoped changed paths. Clean npm ci, syntax, 32 semantic checks, build (1.93 s), browser and API regressions PASS. Core frontend install/build/typecheck PASS, zero npm audit vulnerabilities; core Python locked install and pytest 5/5 PASS (one deprecation warning); diff check and final clean tree PASS. See report for exact commands and limitations.
- Coordinator @ThunderKhan explicitly accepted isolated fixture results and documented residual risks at this exact revision on 2026-12-08. This is not independent reviewer approval. Reduced gate timing/combined Node RSS and bundle measurements recorded; full browser resource metrics unmeasured and accepted as limitation, not claimed complete. No production A2UI, real inference, external deployment or TCT-023 authorization. One implementation PR; DONE only on human merge.
