# VSPH Leads — Milestone Tracker

**30 active tickets · M0–M6 · 2026-12-07**

[Ownership and parallel work](OWNERSHIP.md) · [Template](TEMPLATE.md) · [State](../../STATE.md)

Old 001–003 and 005 retired, never reuse. The backlog defines scope and dependencies; assignments and work follow the single-PR workflow below. A = coordinator; B = colleague. 004 (A), 032 (B) and 033 (A) are integrated and recorded DONE; 034 is assigned to A and in progress. All four have zero implementation dependencies and separate writable directories. 006 integrates all four and gates production work.

## M0 — Feasibility

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-004 — Bounded model/tool experiment](LEADS-004-bounded-research-spike.md) | A | None |
| [LEADS-032 — Independent business discovery feasibility](LEADS-032-business-discovery-probe.md) | B | None |
| [LEADS-033 — Independent website audit feasibility](LEADS-033-website-audit-probe.md) | A | None |
| [LEADS-034 — Independent business contact research feasibility](LEADS-034-contact-research-probe.md) | A | None |
| [LEADS-006 — Integrate and evaluate feasibility](LEADS-006-feasibility-gate.md) | A | LEADS-004, LEADS-032, LEADS-033, LEADS-034 |

## M1 — Discovery and identity

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-007 — Local walking skeleton and shared contracts](LEADS-007-walking-skeleton.md) | A | LEADS-006 |
| [LEADS-008 — Discover from one approved source](LEADS-008-approved-source-adapter.md) | B | LEADS-006 |
| [LEADS-009 — Persist and resolve seed identities](LEADS-009-seed-identity.md) | A | LEADS-007 |
| [LEADS-010 — Discover and persist candidate businesses](LEADS-010-discovery-journey.md) | A | LEADS-008, LEADS-009 |

## M2 — Website intelligence

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-011 — Produce lightweight website screening](LEADS-011-http-screening.md) | B | LEADS-007, LEADS-008 |
| [LEADS-012 — Persist and inspect evidence](LEADS-012-evidence-persistence.md) | A | LEADS-010 |
| [LEADS-013 — Audit public pages on mobile and desktop](LEADS-013-browser-audit.md) | B | LEADS-011 |
| [LEADS-014 — Audit resolved company and inspect history](LEADS-014-audit-journey.md) | A | LEADS-011, LEADS-012, LEADS-013 |

## M3 — Durable agent runtime

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-015 — Select and validate inference provider](LEADS-015-provider-preflight.md) | A | LEADS-007 |
| [LEADS-016 — Configure providers in settings](LEADS-016-provider-settings.md) | B | LEADS-007, LEADS-015 |
| [LEADS-017 — Run typed bounded investigation](LEADS-017-bounded-harness.md) | A | LEADS-014, LEADS-015 |
| [LEADS-018 — Recover and cancel research jobs](LEADS-018-durable-worker.md) | A | LEADS-017, LEADS-012 |
| [LEADS-019 — Monitor and control research runs](LEADS-019-run-monitor.md) | B | LEADS-018 |

## M4 — Qualification and contacts

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-020 — Qualify and score evidence-backed opportunities](LEADS-020-qualification-rules.md) | A | LEADS-014, LEADS-017 |
| [LEADS-021 — Find sourced public business channels](LEADS-021-contact-research.md) | B | LEADS-010, LEADS-011 |
| [LEADS-022 — Review and export qualified opportunities](LEADS-022-review-and-export.md) | A | LEADS-018, LEADS-020, LEADS-021 |

## M5 — Operator workspace

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-023 — Browse businesses and audit evidence](LEADS-023-business-audit-workspace.md) | B | LEADS-014 |
| [LEADS-024 — Configure and launch campaigns](LEADS-024-campaign-source-workspace.md) | B | LEADS-026 |
| [LEADS-025 — Review opportunities and contact evidence](LEADS-025-opportunity-contact-workspace.md) | B | LEADS-022 |
| [LEADS-026 — Run complete campaign from CLI/API](LEADS-026-campaign-end-to-end.md) | A | LEADS-010, LEADS-014, LEADS-018, LEADS-020, LEADS-022 |
| [LEADS-027 — Operate overview and versioned knowledge](LEADS-027-overview-knowledge.md) | B | LEADS-020, LEADS-026 |

## M6 — Pilot and release

| Ticket | Lane | Blocking tickets |
| --- | --- | --- |
| [LEADS-028 — Benchmark baseline versus agent and verify recovery](LEADS-028-evaluation-recovery.md) | A | LEADS-026 |
| [LEADS-029 — Inspect evaluation and verify complete browser journey](LEADS-029-evaluation-ui.md) | B | LEADS-028, LEADS-027, LEADS-025, LEADS-024, LEADS-023, LEADS-019, LEADS-016 |
| [LEADS-030 — Launch, back up, recover and schedule safely](LEADS-030-local-operations.md) | A | LEADS-026, LEADS-028 |
| [LEADS-031 — Assess MVP release readiness](LEADS-031-release-gate.md) | A | LEADS-029, LEADS-030 |

## Retired tickets
- [LEADS-005-source-audit-spike.md](LEADS-005-source-audit-spike.md) — CANCELLED; replaced by 032–034.
- [LEADS-001-local-seed-workspace.md](LEADS-001-local-seed-workspace.md) — CANCELLED.
- [LEADS-002-evidence-backed-site-check.md](LEADS-002-evidence-backed-site-check.md) — CANCELLED.
- [LEADS-003-model-provider-preflight.md](LEADS-003-model-provider-preflight.md) — CANCELLED.

## Single-PR workflow

**One implementation ticket = one PR.** Assignment, implementation, tests, acceptance and closure belong to that PR. No separate approval, claim, closure, reconciliation or reviewer-nomination PRs. This workflow supersedes earlier claim-before-implementation and post-merge closure instructions, including stale boilerplate in existing tickets, START/agent handoffs and historical records. Historical evidence and scope/dependencies are preserved.

### 1. Start

- A direct instruction from the authorized coordinator to implement a named ticket is approval to start its agreed scope. Existing named assignments also authorize the assigned developer to proceed. A copied handoff alone does not grant new authority. Respect coordinator-approved ownership; no self-reassignment.
- Fetch latest upstream main; check ticket, dependencies, current assignments, open PRs and known active branches, scope and shared contracts. Coordinate overlapping paths or unclear ownership; do not start a blocked ticket. The coordinator assigns one owner per ticket and one writer per shared interface. A draft label, absent reviewer nomination or lack of a merged claim commit is not itself a blocker.
- Create/resume a focused feature branch or worktree, record owner, scope and actual base in the ticket on that branch. Share the branch/draft implementation PR or team message so the other developer can see active work. For new work prefer publishing a draft of the same PR early if a shared reservation is needed. No main-branch claim commit required.

### 2. Build and verify

- Implement only approved scope; keep shared files read-only unless specifically assigned. Use actual relevant skills, tests, negative cases and narrow diffs.
- Run available tests and record actual results in the ticket. Where cloud work is used, publish the branch for the coordinator to pull and test on Windows; record supplied output honestly. Missing required evidence blocks merge, not necessarily implementation.
- Commit and publish scoped implementation and ticket updates when instructed to implement; use one PR against organization main. The named-ticket implementation instruction authorizes normal scoped branch commits/push and creation/update of this one PR, but not merging, deployment, paid calls or other external actions. If the user asks only for local changes, respect that limit. Use the same PR for fixes, test evidence, acceptance and closing metadata. Never create a second PR just to update status.
- Keep shared STATE/tracker index static during routine parallel work. The individual ticket and its PR provide current detail; update STATE only when a milestone or coordination decision materially changes, within an otherwise necessary PR.

### 3. Accept and merge

- Provide exact tested code revision, evidence, limitations and scoped diff. Coordinator reviews/accepts the change; for standard isolated work, explicit coordinator acceptance of the tested revision is sufficient, including when coordinator is the implementer (label it coordinator acceptance, not independent review). For high-risk security, data/migration, network, cost, concurrency or production-sensitive work, require distinct human review in addition to tests before merge, unless the coordinator explicitly documents a narrow risk acceptance for that exact revision and remaining limitations. Never override mandatory safety or required technical verification. An agent's self-review is not human review.
- Once required verification and human acceptance are recorded, update the ticket to `DONE (on merge)` on the implementation branch and include it in the **same PR**. This label means closure takes effect only when the PR merges to upstream main; on an unmerged branch it is still IN_REVIEW. Do not write a fictitious future merge hash or review. GitHub's actual merged PR is integration proof. A metadata-only change after tests must not change tested behavior; re-run affected tests on code changes.
- Coordinator merges the accepted PR, then syncs forks/main. No automatic agent merge. No follow-up closure PR: on main, `DONE (on merge)` is DONE if the PR carrying it is merged and required acceptance evidence is present. If an older implementation was already merged without closure, reconcile its actual evidence in the next otherwise-needed PR, not a separate administrative PR.

### 4. Relay

- After implementation and tests, provide exact pull/test commands and a short report; after user supplies local results, update the same branch/PR and prepare it for merge. After merge, hand off the next eligible assigned ticket with repo/remotes, relevant revisions, test results, constraints, blockers and next action. Fresh agents verify Git and read START.md.
- If the coordinator explicitly names the next assignment, it may be recorded in the current implementation PR when dependencies will be satisfied by that merge and ownership does not overlap. This is optional; the next explicit implementation instruction is sufficient. Do not delay current merge for a successor selection or require a successor claim on main.
- If no next ticket is eligible, report the actual dependency or decision needed; never start someone else's work or bypass M0 go/no-go. 

## Status conventions

| Status | Meaning |
| --- | --- |
| DRAFT / READY | Existing backlog item; start on explicit coordinator instruction or confirmed assignment if prerequisites met. READY is optional. |
| IN_PROGRESS | Assigned work on a feature branch, or an active legacy assignment; no merged claim required. |
| IN_REVIEW | Implementation in its one PR; required tests/acceptance or merge pending. |
| DONE (on merge) / DONE | Verified and accepted change; DONE on main only after the corresponding PR merges. Legacy DONE records retain their historical evidence. |
| BLOCKED | Actual unmet prerequisite, missing access, conflict or decision; record the reason. |
| CANCELLED | Withdrawn, ID not reused. |

## Historical closure records

The following exceptions document decisions under the previous process. They remain historical facts and do not create additional approval gates under the single-PR workflow.

### LEADS-004 one-time closure exception

Coordinator @ThunderKhan explicitly accepted the already-integrated LEADS-004 standalone synthetic runtime and directed closure on 2026-12-07. For this exact integrated revision (`83dfc5d481b8f3ff40d5abc476da34bc212683c0`, PR #5) only, coordinator acceptance plus the recorded historical Linux/Windows verification replaces the distinct-human-review gate for retrospective DONE reconciliation. No independent human review occurred or is credited. This exception becomes effective only when this governance change is integrated by the coordinator. Rationale: reconcile an already merged, personally verified fixture-only spike without misrepresenting review; residual risk is absence of a second human assessment. This does not waive independent review for LEADS-032, LEADS-033, LEADS-034, LEADS-006, later changes to LEADS-004, or production work, and does not authorize live/paid requests or alter the M0 go/no-go gate.

### LEADS-033 one-time closure exception

Coordinator @ThunderKhan explicitly accepted the already-integrated LEADS-033 synthetic website audit probe and authorized a ticket-specific retrospective independent-review exception on 2026-12-07. For integrated revision `0212aea81f93c29cd3ccd66c4ac6918a3ca9a9d6` ([PR #7](https://github.com/vsph-global/vsph-leads/pull/7)) only, coordinator acceptance and recorded Linux/Windows verification (20/20 each, fixture compatibility 3/3) replace the distinct-human-review gate for retrospective DONE reconciliation. No submitted independent human review occurred or is credited. Rationale: reconcile the already merged, tested synthetic-only probe without misrepresenting review; residual risk is absence of a second human assessment. Effective only on coordinator integration of this governance change. The prior LEADS-004 exception remains limited to its own revision; neither exception waives review for LEADS-032, LEADS-034, LEADS-006, future changes or production work.

## Ticket records and dependency rules

Use one Markdown record per ticket, with scope, owner, dependencies, paths, acceptance criteria, test evidence, human acceptance and PR link. Reserve new IDs through coordinator agreement. Do not duplicate tracker records in GitHub Issues. Use Git and actual accepted behavior to establish dependency satisfaction, not a status word alone. Existing completed ticket evidence must not be rewritten to imply tests or reviews that never happened. If a legacy record has a review discrepancy (e.g. LEADS-032), the coordinator can inspect its merged revision and explicitly accept or request fixes within the next relevant implementation PR; no standalone governance reconciliation is required. A high-risk dependency still needs its applicable review/risk decision.

See [ownership](OWNERSHIP.md), [engineering](../../ENGINEERING.md), [MVP](../02_MVP.md) and [template](TEMPLATE.md). No automatic live calls, outreach, secrets, deployment or production work before required milestone decisions.
