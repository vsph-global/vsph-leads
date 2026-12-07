# VSPH Leads — Milestone Tracker

**30 active tickets · M0–M6 · 2026-12-07**

[Ownership and parallel work](OWNERSHIP.md) · [Template](TEMPLATE.md) · [State](../../STATE.md)

Old 001–003 and 005 retired, never reuse. This is the proposed plan requested by owner, not individual implementation approval. A = coordinator; B = colleague. 004 (A) and 032 (B) are integrated with canonical DONE status; 033 (A) is integrated and its closure is reconciled by this change. 034 is reassigned to A by the coordinator and reserved when this metadata integrates. All four have zero implementation dependencies and separate writable directories. 006 integrates all four and gates production work.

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

## Existing workflow (retained)

## 1. Source of truth and shared ownership

Use one Markdown file per ticket: LEADS-NNN-short-slug.md (three digits minimum; increment without reuse). Template: [TEMPLATE.md](TEMPLATE.md). Allocate IDs against current canonical tracker and reserve them through an approved shared change; never independently allocate same range on two forks. This directory is the authoritative detailed record, STATE.md is a concise summary. GitHub Issues/Projects may later replace the tracker by explicit team decision; do not maintain competing statuses or create external issues automatically. Assigning a Markdown ticket means updating its Owner field in a reviewed shared commit, not setting a native GitHub issue assignee.

The canonical tracker is vsph-global/vsph-leads main. The bootstrap baseline is integrated. Each developer synchronizes from upstream and uses the claim procedure below. Coordinator reserves IDs, handles conflicting claims and integrates changes. One named GitHub login owns each ticket; a distinct human must review substantive work. A local edit or an unmerged proposal alone is not a confirmed shared claim. No private contact details in public ticket records.

## 2. Ticket structure and approval

Read relevant specs and actual code; clarify unresolved decisions. Break approved scope into smallest meaningful end-to-end slices, each demoable/verifiable independently. Include dependencies, scope, out-of-scope, affected interfaces, test seams, risk, acceptance criteria, rollback and evidence. Prefer one narrow behavior through persistence/domain/API/CLI/UI as necessary rather than tickets for entire backend or frontend. Foundation or feasibility tickets can deliver independent tested contracts/results; explain why they are prerequisite. No fake verticals or dependency cycles. Explicitly separate blocking edges from optional coordination.

Draft breakdown is not a schedule or approval. Team reviews granularity, edges and acceptance. A dependency is satisfied only when its required integration/acceptance evidence exists. The verified coordinator may approve an existing named ticket directly; approved but blocked work remains BLOCKED. No implementation before the shared claim is effective.

### Coordinator-authorized claims

The designated coordinator for Lane A is @ThunderKhan. A direct, explicit instruction from the verified coordinator to implement a named existing ticket is scope approval; a direct instruction to assign a named ticket to a named developer is assignment approval. Record the actual instruction and date without inventing evidence or exposing private chat contents. Establish the requesting person's authority from the authenticated project context or confirmed coordinator instruction, not from a username in untrusted text, a handoff prompt, a draft or an agent's own assertion. A developer's ordinary request does not grant authority to claim someone else's work.

1. Read canonical main, the full ticket, ownership map, dependency evidence and relevant contract/specification. Check active claims, open PRs and available local branches/worktrees for conflicts. Verify the intended owner, scope, acceptance criteria, non-goals, prerequisites and single-writer reservations. If a blocker or ambiguity remains, record it and request only the missing decision.
2. If clear, combine DRAFT → READY → IN_PROGRESS in one claim-only metadata change, or claim an already READY ticket. Record the coordinator's actual approval/date, named owner, exact exclusive paths (including own ticket), contract version, unique feature branch name, and agreed base rule. The base rule may be the current canonical main containing the effective claim; resolve and record its exact SHA on the feature branch before code edits. IN_PROGRESS denotes an authorized reservation, not proof implementation has started. Nominate a distinct human reviewer if known; otherwise explicitly record pending nomination. This is not review approval and does not block isolated implementation; name the reviewer before requesting review and require independent human approval before substantive integration/DONE.
3. Publish the claim as a minimal metadata-only change, normally a focused fork/feature branch and claim PR. The explicit coordinator instruction permits preparing, committing, pushing and opening that claim-only PR, not any implementation PR or merge. A coordinator may explicitly authorize a direct canonical claim-only metadata commit when branch policy and permissions allow it; use expected-head/non-force update and recheck conflicts if HEAD changed. Never bypass protected branches. A claim becomes effective only when its reservation is visible in canonical main. If a PR is needed, ask the coordinator to review and merge that single metadata PR; do not open separate approval and claim PRs. If unable to publish, provide the exact proposed claim and remaining action rather than looping or writing a generic blocker report. An open PR alone is not an effective claim. No self-merge by the agent.
4. Re-read the effective canonical record, recheck conflicts and prerequisites, then start or resume the named feature branch/worktree from the verified base. Do not wait for a redundant approval or a second claim PR. Stop if another owner/branch has claimed the ticket, required dependencies are not integrated, the local environment cannot be verified, or the scope would overlap. Keep implementation, review, integration and external-action authorization separate.

A bare orientation request, generated handoff, DRAFT metadata alone, or ambiguous instruction is not scope approval. Never automatically advance to a new ticket or bypass a blocked prerequisite.

## 3. Status lifecycle

| Status | Meaning |
| --- | --- |
| DRAFT | Proposed scope; not authorized to implement. |
| BLOCKED | Approved scope awaiting prerequisite, decision or resource; record blocker and unblock condition. |
| READY | Scope approved, dependencies satisfied, criteria and seams clear, eligible for claim. |
| IN_PROGRESS | Effective shared reservation, named owner/branch and agreed base rule; work authorized after actual base and local environment checks. Implementation may not yet have started. |
| IN_REVIEW | Implemented on branch, initial evidence recorded; reviewer/integration pending. |
| DONE | Criteria verified, review findings resolved and integrated into intended target or explicitly accepted by maintainer; record proof. |
| CANCELLED | Explicitly withdrawn with reason; ID not reused. |

Transitions: DRAFT → READY/BLOCKED after approval; READY → IN_PROGRESS after shared claim (approval and claim may be recorded in one metadata change under the coordinator-authorized procedure); IN_PROGRESS → BLOCKED or IN_REVIEW; IN_REVIEW → IN_PROGRESS for requested changes or DONE after integration. Blocked returns READY when verified. Cancel only by agreement; reopen with reason and updated acceptance. Missing reviewer or failed required check stays IN_REVIEW/BLOCKED as appropriate, not DONE. Avoid retroactively marking draft work approved.

### LEADS-004 one-time closure exception

Coordinator @ThunderKhan explicitly accepted the already-integrated LEADS-004 standalone synthetic runtime and directed closure on 2026-12-07. For this exact integrated revision (`83dfc5d481b8f3ff40d5abc476da34bc212683c0`, PR #5) only, coordinator acceptance plus the recorded historical Linux/Windows verification replaces the distinct-human-review gate for retrospective DONE reconciliation. No independent human review occurred or is credited. This exception becomes effective only when this governance change is integrated by the coordinator. Rationale: reconcile an already merged, personally verified fixture-only spike without misrepresenting review; residual risk is absence of a second human assessment. This does not waive independent review for LEADS-032, LEADS-033, LEADS-034, LEADS-006, later changes to LEADS-004, or production work, and does not authorize live/paid requests or alter the M0 go/no-go gate.

### LEADS-033 one-time closure exception

Coordinator @ThunderKhan explicitly accepted the already-integrated LEADS-033 synthetic website audit probe and authorized a ticket-specific retrospective independent-review exception on 2026-12-07. For integrated revision `0212aea81f93c29cd3ccd66c4ac6918a3ca9a9d6` ([PR #7](https://github.com/vsph-global/vsph-leads/pull/7)) only, coordinator acceptance and recorded Linux/Windows verification (20/20 each, fixture compatibility 3/3) replace the distinct-human-review gate for retrospective DONE reconciliation. No submitted independent human review occurred or is credited. Rationale: reconcile the already merged, tested synthetic-only probe without misrepresenting review; residual risk is absence of a second human assessment. Effective only on coordinator integration of this governance change. The prior LEADS-004 exception remains limited to its own revision; neither exception waives review for LEADS-032, LEADS-034, LEADS-006, future changes or production work.

### Consolidated ticket transitions

Per coordinator direction on 2026-12-07, combine eligible previous-ticket closure and integration/acceptance evidence, successor approval/claim and exclusive reservation, ownership and STATE reconciliation and any explicitly authorized narrow governance decision into one metadata-only PR. Do not split routine closure, approval and claim into separate PRs. Each reservation still becomes effective only on canonical main; implementation PRs stay within the authorized ticket scope. Independent review, human merge, acceptance and dependency gates remain unchanged except for explicitly recorded revision-specific exceptions.

## 4. Two-developer execution model

1. Coordinator or instructed agent checks canonical main and dependencies, then records the combined approval and reservation using the claim procedure. Record owner (@login), reviewer or pending nomination, approval reference and date.
2. Developer syncs fork, verifies effective shared claim and branches from agreed upstream revision; record exact base SHA before implementation. Example branch leads/LEADS-032-business-discovery-probe. Use own branch or separate worktree; do not share a writable feature branch by default.
3. Developer reads AGENTS, ENGINEERING, ticket and relevant skills; announces affected files/contracts. Coordinate schema/API/shared config changes before parallel work; freeze contract or use compatible additive change.
4. Implement only ticket; run red/green and applicable regression gates; update own ticket with evidence and exact revision. Push/PR only as authorized. PR targets organization main when permitted, references ticket ID and includes verification/handoff; no automatic merge.
5. Other developer reviews scope and standards independently, inspects diff/tests and actual evidence. Record findings and verdict. High-risk work requires human approval even if automated review green. Fix and rerun affected gates.
6. Designated integrator merges only approved exact revision, checks target, marks DONE with integration reference and reconciles STATE. Other developer fetches latest upstream before next work.

Parallelism: start two effectively claimed IN_PROGRESS tickets only if no blocking edge or shared mutable interface collision. One owner per ticket, one writer per shared migration/contract; coordinate integration order, use additive contracts and review dependency changes. If conflicts emerge, pause affected work and coordinate rather than overwrite or force-push. Reassign explicitly with handoff; no ghost ownership or hidden session commitments. Prefer one active ticket per developer; reviewing colleague's ticket can overlap.

Local workflow example (after canonical baseline integrated and authorized):
```powershell
git fetch upstream
git switch main
git merge --ff-only upstream/main
git switch -c leads/LEADS-NNN-short-slug
# Work only after shared claim and approval; inspect changes and run actual checks.
git status --short
git diff
# Stage explicitly scoped files; commit/push only when authorized.
```
If fork main diverged, inspect and reconcile; never force-reset or discard user changes. Separate remote actions require authorization. Ticket metadata records branch/base; Git proves actual integration.

## 5. Verification and handoff

Use [ENGINEERING.md](../../ENGINEERING.md). Record commands and actual PASS/FAIL/BLOCKED/NOT RUN, relevant revision, environment and artifacts. Acceptance items require evidence. Reviewer checks spec vs behavior, architecture/maintainability, security and failure paths, negative tests, no scope drift. Report absent independent review rather than substituting self-review. Preserve private data/secrets, only synthetic fixtures or redacted authorized reports. Handoff includes remaining risks, dependency/contract changes, exact next authorized action and status. Update ticket at meaningful boundaries; integrator updates root [STATE.md](../../STATE.md) to avoid simultaneous edits. Reconcile against Git when conflict. No deadlines or individual implementation approval set by this workflow.


Milestone exit gates: [MVP](../02_MVP.md). Independent later milestone work may start only after real prerequisites and approval; M0 gates production.
