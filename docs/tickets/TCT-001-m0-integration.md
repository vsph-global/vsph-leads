# TCT-001 — Verify and integrate the four M0 probes

- Milestone: M0
- Track: Gate
- Status: IN_REVIEW
- Owner: @ThunderKhan
- Branch: `tct/TCT-001-m0-integration`
- Base: `46d86046f2f8a236b945de81b0b2cc2e8a15166c` (upstream and fork main verified)
- Blocked by: None (after planning PR merges and scope is accepted)
- Suggested parallel partner: [TCT-002](TCT-002-discovery-ux-prototype.md)
- Shared-file writer: Not needed; integration, report and this record only. TCT-002 runs independently.

## Outcome

Run the existing four fixture probes, reconcile historical 032/034 acceptance evidence and join candidates/audits/contacts/runtime through an adapter. Record coordinator go/no-go, preserving unresolved limitations.

## Write boundary

- `spikes/m0/integration/**`
- `docs/feasibility/m0-report.md`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Do not edit producer code without an agreed scope expansion in the same PR; if defects need a separate behavior slice, add a real blocker. No unauthorized live/provider call.

## Acceptance and verification

- [x] Reproduce four probe outputs and exact revision evidence; reject identity/evidence mismatch and blocked-as-failed; deterministic baseline versus mocked assessment; interrupt/recover; document actual or NOT RUN model/source/cost/RAM/latency and source-adapter contract. No production until affirmative human gate.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [M0_FEASIBILITY.md](../M0_FEASIBILITY.md), [11_EVALUATION.md](../11_EVALUATION.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implementation evidence: [M0 feasibility report](../feasibility/m0-report.md). All four original CLI fixtures matched their expected JSON; 24 CLI invocations including six joined completed assessments, one budget-limited assessment, and two interruption/recovery/replay sequences. Integration unit tests 10/10 and original corrective contact suite 25/25 PASS in isolated Linux Python 3.13.5, using upstream-blob-verified inputs and sources. Existing discovery/runtime/website regression suites and Windows execution NOT RUN in this session; exact commands in report. No live calls or provider inference. Technical reproduction does not retroactively supply independent review for LEADS-032 or human acceptance for LEADS-034.

Review: agent self-review only; independent human risk review or explicit coordinator risk decision, remaining regression runs and coordinator acceptance pending. No affirmative M0 gate. Keep IN_REVIEW. No automatic merge.
