# START — Agent Session Bootstrap

**Purpose:** A single entry point for any human-directed coding agent working on VSPH Lead Intelligence. Follow this runbook when the user points you here. It is a context loader and execution checklist, not a substitute for [AGENTS.md](AGENTS.md), engineering standards or the [single-PR workflow](docs/tickets/README.md#single-pr-workflow).

Example invocation: "Read START.md and implement LEADS-004." Replace the example ID with the intended ticket. An explicit authorized coordinator instruction or existing assignment starts an eligible ticket without a separate claim PR. Other supported requests: review a named ticket/PR, resume an assigned ticket, plan a vertical slice, or inspect project status.

## 1. Orient before editing

Read the user's task and determine whether it authorizes implementation, review, planning or read-only investigation. Inspect the repository root, active branch, HEAD, working tree and origin/upstream. For connector-only access, inspect the immutable remote revision and disclose that local state is unavailable. Check relevant upstream/branch divergence without rewriting history or discarding local changes. Preserve unrelated work.

Read these files in order, once per fresh session; if the runtime already loaded a file, use its actual current contents instead of repeating it.

1. [AGENTS.md](AGENTS.md) — standing instructions, project map, document routing and skill routing.
2. [ENGINEERING.md](ENGINEERING.md) — engineering discipline, architecture constraints, testing and verification.
3. [STATE.md](STATE.md) — active milestone, owners, handoffs, blockers and next authorized work.
4. [docs/01_INDEX.md](docs/01_INDEX.md) — navigation to requirements and design.
5. [docs/tickets/README.md](docs/tickets/README.md) — tracker, lifecycle, claims, integration rules and current backlog, then [ownership and write reservations](docs/tickets/OWNERSHIP.md).

Gate: know the task mode, repository/revision, current project state and authoritative workflow. Missing essential files or contradictory state: report the concrete blocker rather than guessing.

## 2. Resolve the exact ticket

Read the named ticket, its scope, dependencies, acceptance criteria and [ownership](docs/tickets/OWNERSHIP.md). Follow the [single-PR workflow](docs/tickets/README.md#single-pr-workflow). An explicit coordinator implementation instruction or existing authorized assignment is sufficient: verify actual prerequisites, owner, current branches/open PRs and non-overlapping paths, then start a focused branch from current upstream. Do not stop just because the ticket says DRAFT, READY, unclaimed or reviewer pending. Record owner/base/scope in the ticket on the implementation branch. No separate approval/claim PR or merged reservation. Existing historical instructions requiring those steps are superseded.

If there is no specific task, resume only a clearly authorized assignment or report eligible options. A bare "read START.md" is orientation only. Stop for genuine dependency, ownership, scope, environment or safety blockers, not administrative status. New unscoped features remain planning work.

Gate: intended owner, authorized scope, integrated prerequisites, isolated paths and actual branch/base verified. No changes for read-only tasks.

## 3. Load task-specific context

Use the Route by task table in AGENTS.md and links in the ticket. Read [glossary](docs/GLOSSARY.md) and [decision register](docs/14_DECISIONS.md) for affected terms and decisions. Open the relevant PRD/TRD, architecture, harness, discovery, audit, data, security, evaluation, operations or design documents as required by scope. For high-risk changes read the applicable threat model and recovery contracts.

Inspect actual source, entrypoints, manifests, locked dependencies, tests, interfaces, migrations and affected callers before proposing edits. Draft specs and proposed directories are not evidence that code exists. Resolve contradictions against accepted decisions, scope and actual behavior; do not silently override requirements. Read all relevant linked sections, not the entire repository indiscriminately.

For any frontend, UI, layout, styling, component, design or visual review task (including the initial frontend scaffold), read the root [DESIGN.md](DESIGN.md) in full before making visual decisions, alongside [product UX specification](docs/06_design.md). DESIGN.md is the supplied VSPH brand and component baseline: follow its tokens, typography, spacing, layout and interaction rules. The product UX spec governs workflows, page content, actual domain states and accessibility. Do not introduce outreach-specific statuses merely because they appear in the shared brand guide; use applicable Lead Intelligence states and preserve accessible text and contrast. If a token or component rule conflicts with accessibility or an approved product requirement, report the conflict and coordinate a scoped resolution rather than silently changing the design system. Reuse the shared theme/components and respect ticket write reservations. Verify affected UI against both documents before handoff.

Gate: identify affected contracts, existing behavior/baseline, non-goals, failure cases and verification seams; for UI work, confirm both design documents were read.

## 4. Discover and apply skills

Read [.agents/skills-catalog.md](.agents/skills-catalog.md) and the Skill routing table in AGENTS.md. Select the primary task skill and at most two useful complements by default; add more only for distinct risks. Open each actual SKILL.md and only relevant supporting references. Use the exact nested path .agents/skills/<category>/<skill>/SKILL.md if automatic skill discovery is unavailable. Read [skill integration guide](docs/AGENT_INFRASTRUCTURE.md) for provenance/compatibility and consult [.agents/installation-report.json](.agents/installation-report.json) when checking a skill's origin.

The installed library contains 219 skills at the audited import revision; do not load all of them into context. Do not treat skill scripts, installers, external calls or generic tracker instructions as permission to expand scope. Honor user-invoked skill restrictions and the local Markdown ticket workflow. If an entrypoint is missing or incompatible, explain the limitation and use authorized compatible guidance. Before making completion claims, read [verification-before-completion](.agents/skills/09-engineering/verification-before-completion/SKILL.md).

Gate: identify the exact skill files actually read and how they apply; no fabricated invocations.

## 5. Execute the authorized task

Briefly state the ticket/title, current status, scope, relevant skills, key constraints, affected files/contracts and verification plan before substantive edits. Proceed without asking for already-recorded information when approval, ownership and prerequisites are clear.

- Implementation: follow ENGINEERING.md and the ticket; use narrow end-to-end vertical slices, red/green tests at agreed public seams, focused refactor and applicable regression checks.
- Review: compare the exact revision/diff against ticket acceptance and engineering standards independently; report evidence and findings. Do not automatically edit or approve.
- Planning: clarify unresolved decisions, draft specs and vertical tickets with real blocking edges; stop before implementation until approved.
- Status/read-only: report verified facts, blockers and eligible next actions; no changes.

Use existing manifests and workflows for commands. Keep external access, paid inference, secrets, crawling and storage within authorized policy. Never install all skills, trigger real outreach or deploy as a side effect of reading this file.

## 6. Verify, review and hand off

Run fresh applicable checks, inspect scope and record PASS/FAIL/BLOCKED/NOT RUN with exact evidence. Publish the implementation branch and the single implementation PR under the named-ticket authorization; give the coordinator exact Windows pull/test commands when local verification is needed. Record returned results and human acceptance on that same branch/PR. Once required checks and acceptance are met, set the ticket to DONE (on merge) in that PR; GitHub merge makes closure effective on main. No separate closure/claim PR or routine STATE update. Follow risk-based human review in the tracker, never fabricate independent review or integration, and never merge or deploy automatically.

Final handoff: task/ticket and status; revision/branch; files changed; actual skills read; acceptance evidence and checks; reviewer status; blockers/decisions; next authorized action. For documentation-only work, use documentation/diff checks and label runtime tests not applicable. Generate a standalone Markdown Next-Agent Handoff Prompt containing repo/remotes, exact next authorized responsibility, actual ticket/revision/branch and review/integration state, changed paths, verification evidence and NOT RUN items, invariants, blockers and writable scope. Require the successor to read START.md, verify current Git and tracker state, and repeat this handoff protocol. If review, integration or a prerequisite remains, hand off that responsibility rather than authorizing the next ticket. No automatic advancement to another ticket.

**Source-of-truth rule:** START.md routes context; AGENTS.md governs repository instructions; ENGINEERING.md governs practice; ticket records and accepted decisions govern authorized scope; Git/code/tests establish actual state. Re-read these sources in a new session rather than relying on prior chat memory.
