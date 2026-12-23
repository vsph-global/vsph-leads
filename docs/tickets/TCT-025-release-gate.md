# TCT-025 — Verify integrated MVP and record release decision

- Milestone: M6
- Track: Gate
- Status: IN_PROGRESS (local feature branch verified; human/live acceptance pending)
- Owner: @ThunderKhan (local handoff)
- Blocked by: [TCT-009](TCT-009-browser-audit.md), [TCT-016](TCT-016-overview.md), [TCT-022](TCT-022-local-operations.md), [TCT-024](TCT-024-evaluation.md)
- Suggested parallel partner: None; integration gate
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Validate final integrated local journey and produce human go/no-go, versioned evidence and rollback/known limitations. No deployment implied.

## Write boundary

- `docs/feasibility/release-report.md`
- `tests/release/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Not a blanket fix ticket; defects get scoped slices. No release if required safety/quality gates unmet.

## Acceptance and verification

- [ ] Clean install/restart, Windows and representative low-resource host, approved live source/provider viability or explicit blocking NOT RUN, security/recovery/export, core without optional assistant/A2UI; optional features either accepted/tested or disabled. Human decision based on exact revision.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [02_MVP.md](../02_MVP.md), [11_EVALUATION.md](../11_EVALUATION.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Local handoff evidence recorded in [release report](../feasibility/release-report.md), branch `feat/local-product-completion` on the personal fork. Automated offline verification is recorded; direct Windows and live-provider testing and human acceptance remain outstanding. No deployment or merge claimed.
