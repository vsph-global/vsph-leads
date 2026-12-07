# TCT-001 — Verify and integrate the four M0 probes

- Milestone: M0
- Track: Gate
- Status: DONE (merged #13; restricted coordinator acceptance recorded below)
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
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review; historical reconciliation explicitly authorized in the TCT-003 implementation PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [M0_FEASIBILITY.md](../M0_FEASIBILITY.md), [11_EVALUATION.md](../11_EVALUATION.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implementation evidence: [M0 feasibility report](../feasibility/m0-report.md). All four original CLI fixtures matched their expected JSON; 24 CLI invocations including six joined completed assessments, one budget-limited assessment, and two interruption/recovery/replay sequences. Integration unit tests 10/10 and all four original suites (runtime 15/15, discovery 20/20, website 20/20, corrective contacts 25/25) PASS in isolated Linux Python 3.13.5: 90/90 total, upstream-blob-verified inputs, sources and test files. Windows execution and full-checkout verification NOT RUN; exact commands in report. Implementation commit c28efc6b0e6861cf0a9e37a4d529a6a88a9bff2d; GitHub comparison confirms exactly four authorized paths and matching tested implementation/test blobs. Draft PR creation BLOCKED by GitHub 403; open the single implementation PR manually. No live calls or provider inference. Technical reproduction does not retroactively supply independent review for LEADS-032 or human acceptance for LEADS-034.

Review: agent self-review only; independent human risk review or explicit coordinator risk decision, Windows verification and coordinator acceptance pending. No affirmative M0 gate. Keep IN_REVIEW. No automatic merge.

## Coordinator acceptance addendum — 2026-12-07

At accepted upstream/fork revision `15fa8de3a3527906f7ef77348000b96741ac5678`, @ThunderKhan explicitly authorized a **restricted M0 GO** for the local-only synthetic production foundation, including TCT-003. The coordinator accepted the recorded Linux and prior-session Windows synthetic verification evidence, resolved LEADS-032's historical review discrepancy by exact-revision narrow coordinator risk acceptance (not independent human approval), and accepted LEADS-034's corrective implementation. The TCT-001 integration code/test blobs in the Windows-tested revision `7b063842e66001270bbcf6960bd56bfaaabf6e6a` and current upstream match (defcc03102a6422ef3d492c5991178b300456c7a and af733f9fa419c8acf4ff6742ac87f4710c5d4a4b). Prior-session Windows results accepted by the coordinator: runtime 15/15, discovery 20/20, website 20/20, contacts 25/25, integration 10/10 (90/90). No new Windows run or independent review is claimed here. PR #13 remains historically merged with no submitted review or discussion. This addendum reconciles the earlier report without falsifying its original observations.

Authorized: synthetic manual seeds, local persistence, local CLI/API/UI, and isolated synthetic verification. NOT authorized: live discovery, paid model calls, actual prospect data collection, external data transfer, outreach or deployment. Actual source/provider quality, cost/latency, inference memory and live-source approval remain NOT RUN/unresolved and must be addressed at the appropriate later gate. The coordinator explicitly authorized this narrowly scoped historical metadata reconciliation inside the TCT-003 implementation PR; no separate status PR. No blanket risk waiver for new production code.
