# TCT — Development tracker

**Motto: One ticket. One PR. One demonstrable outcome.**

The discovery-first v0.3 backlog replaces the retired LEADS system on integration. Each ticket is a narrow vertical slice through only the layers needed to prove user value, or a separately falsifiable feasibility/release gate. IDs start at TCT-001. No active claims, implementation or new acceptance is asserted by this planning PR. Historical evidence remains at [pre-reset revision](https://github.com/vsph-global/vsph-leads/tree/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets), with [M0 feasibility](../M0_FEASIBILITY.md) preserved.

## Workflow

1. **Pick and start.** After coordinator accepts this backlog and it merges, either developer may pick an OPEN eligible ticket without a claim/approval PR. Check actual merged prerequisite behavior, upstream, open PRs, branches and teammate's intended work. A short team message or publishing a feature branch/draft of the same PR is sufficient to signal intent; no mandatory pre-claim, waiting for acknowledgement on a non-overlapping scope, or metadata commit. A prior explicit assignment takes precedence; if the same ticket or shared file is already being changed, choose a different eligible slice or coordinate. Agent execution still needs a human instruction, not automatic permission from the backlog. No production before affirmative M0 gate.
2. **Build.** Branch from current upstream, e.g. `tct/TCT-005-source-discovery`; use own fork/worktree. Keep local feature ownership and contracts per [parallel rules](PARALLEL.md). Red/green focused checks, integrate only necessary layers and preserve existing behavior. No cross-slice implementation, unauthorized live/paid calls, outreach or deployment.
3. **Publish one PR.** Claim/owner, implementation, tests, correction, review and closure belong to that single PR. Ticket may remain OPEN in main throughout local development. On publication update owner/branch/base and scope in its own file, and set IN_REVIEW; if all evidence/acceptance already recorded use DONE (on merge). No standalone claim, review, closure, synchronization or status PR. Additional commits on the same PR are allowed; no force-push or automatic merge. A draft PR is optional, never a second PR.
4. **Review and merge.** Include exact tested code revision, actual checks, limitations, peer/coordinator review and fixes in the same PR. Standard isolated work: explicit coordinator acceptance sufficient, not called independent review. High-risk shared contracts/migrations, security/network/model cost/concurrency/production changes require distinct human review or exact-revision documented narrow risk acceptance; required technical checks cannot be waived. Author/agent self-review is not independent human review. Mark DONE (on merge) only after required checks and human acceptance. Human maintainer merges; integrated PR and actual behavior make it DONE. If a PR is already merged with unresolved evidence, resolve in the next otherwise-needed PR or a genuine defect slice, never falsify historical evidence. Sync forks by fast-forward; no separate closure PR.
5. **Relay.** Provide exact pull/test commands, current revision, evidence and next eligible options. Do not assign colleague or claim successor in current PR unless explicitly agreed. No shared tracker index/STATE edits on routine tickets. Add/split backlog only when needed, with coordinator agreement and real blocker edges; no duplicate GitHub issues.

States: OPEN (dependencies may gate eligibility; no separate READY/CLAIMED required), IN_PROGRESS (optional in branch/PR, not a prerequisite), IN_REVIEW, DONE (on merge)/DONE, BLOCKED (actual dependency/decision), DEFERRED (optional/withdrawn). Owner is Unassigned until claimed in the implementation PR; visibility comes from team coordination and branch/PR, not status ceremony. Never reuse IDs. GitHub PR and ticket on upstream are evidence, not duplicated status boards.

## Backlog (stable index; individual ticket and PR hold live state)

### Work wave 1 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-001 — Verify and integrate the four M0 probes](TCT-001-m0-integration.md) | None | Slot |
| [TCT-002 — Validate discovery-first interaction with a fixture prototype](TCT-002-discovery-ux-prototype.md) | None | No |

### Work wave 2 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-003 — Import a seed and find it in the local workspace](TCT-003-seeded-discovery.md) | TCT-001, TCT-002 | Slot |
| [TCT-004 — Test optional A2UI with an isolated fixture comparison](TCT-004-a2ui-feasibility.md) (optional) | TCT-002 | No |

### Work wave 3 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-005 — Discover sourced businesses and persist unique identities](TCT-005-source-discovery.md) | TCT-003 | Slot |
| [TCT-006 — Inspect a stored company and its provenance](TCT-006-company-profile.md) | TCT-003 | No |

### Work wave 4 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-007 — Run bounded HTTP screening and inspect evidence](TCT-007-http-audit.md) | TCT-005, TCT-006 | Slot |
| [TCT-008 — Select a research skill and preview its effective plan](TCT-008-skill-draft.md) | TCT-003, TCT-006 | No |

### Work wave 5 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-009 — Inspect sampled desktop and mobile website evidence](TCT-009-browser-audit.md) | TCT-007 | Slot |
| [TCT-010 — Configure and preflight OpenAI and local Ollama](TCT-010-provider-settings.md) | TCT-003 | No |

### Work wave 6 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-011 — Start and recover one deterministic audit run](TCT-011-durable-run.md) | TCT-007, TCT-008 | Slot |
| [TCT-012 — Refine and compare stored intelligence without inference](TCT-012-stored-search-compare.md) | TCT-006, TCT-007 | No |

### Work wave 7 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-013 — Run one bounded model-assisted company investigation](TCT-013-adaptive-research.md) | TCT-010, TCT-011 | No |
| [TCT-014 — Find public business contact evidence and display uncertainty](TCT-014-contact-research.md) | TCT-005, TCT-007, TCT-011 | Slot |

### Work wave 8 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-015 — Produce evidence-backed opportunity ranking](TCT-015-qualification.md) | TCT-013, TCT-014 | Slot |
| [TCT-016 — Show actionable local research dashboard](TCT-016-overview.md) | TCT-011, TCT-012 | No |

### Work wave 9 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-017 — Save and review qualified leads with audit history](TCT-017-review-collections.md) | TCT-015 | Slot |
| [TCT-018 — Launch a full campaign from skill or saved draft](TCT-018-campaign-journey.md) | TCT-005, TCT-008, TCT-011, TCT-013, TCT-014, TCT-015 | No |

### Work wave 10 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-019 — Export selected sourced opportunities safely](TCT-019-review-export.md) | TCT-017 | No |
| [TCT-020 — Edit and validate versioned service and targeting rules](TCT-020-knowledge-versioning.md) | TCT-015, TCT-018 | Slot |

### Work wave 11 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-021 — Explain stored evidence and draft a research plan in optional chat](TCT-021-contextual-assistant.md) (optional) | TCT-010, TCT-012, TCT-018 | No |
| [TCT-022 — Launch, back up, restore and schedule a local campaign](TCT-022-local-operations.md) | TCT-018, TCT-020 | Slot |

### Work wave 12 — parallel candidates

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-023 — Render optional validated research plan and comparison via A2UI](TCT-023-a2ui-surface.md) (optional) | TCT-004, TCT-021 | No |
| [TCT-024 — Evaluate end-to-end research and operator workflow](TCT-024-evaluation.md) | TCT-018, TCT-019, TCT-020 | No |

### Work wave 13 — integration gate

| Ticket / outcome | Actual blockers | Shared writer |
| --- | --- | --- |
| [TCT-025 — Verify integrated MVP and record release decision](TCT-025-release-gate.md) | TCT-009, TCT-016, TCT-022, TCT-024 | Slot |

Waves are suggested pairs, not mandatory synchronization barriers or fixed person assignments. Pick any eligible disjoint slice; the next wave may start as soon as its own blockers are accepted. Actual contract/registration/migration collisions override the schedule. Optional TCT-004/021/023 do not block core MVP; disable/defer if not viable. TCT-025 requires the core gate and explicitly verifies optional features if enabled. No numeric timelines or staffing assumptions.

See [parallel execution](PARALLEL.md), [template](TEMPLATE.md), [state](../../STATE.md), [MVP](../02_MVP.md) and [decision register](../14_DECISIONS.md).
