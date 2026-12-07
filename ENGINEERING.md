# VSPH Lead Intelligence — Engineering Handbook

**Scope:** Humans and AI coding agents. **Status:** Repository working standards, 2026-12-04.

This is a greenfield, local-first intelligence system, not the VSPH CRM. The handbook defines how to work, not permission to start implementation. Read [AGENTS.md](AGENTS.md), [STATE.md](STATE.md), the authorized scope and [TCT tracker](docs/tickets/README.md) and relevant [specifications](docs/01_INDEX.md). Confirm actual code, manifests, approved requirements and Git revision before acting. Draft architecture is not established implementation.

## 1. Engineering values and accountability

Adapted from the [No AI Slop Manifesto](https://www.slopmanifesto.com/) (a collective AIE Code Summit 2026 statement) and [Matt Pocock's Skills for Real Engineers](https://github.com/mattpocock/skills). These are separate sources, not an attribution of the manifesto to one person.

- Human owners remain accountable for the intent, maintainability and consequences of AI-assisted work. Review what matters before sharing it; disclose material AI assistance and distinguish human review from agent review.
- Measure useful verified outcomes, not code volume, token usage, commits, parallel agents or apparent speed. Optimize the colleague's review time as well as authoring time.
- Read the code, domain, prior art and constraints before changing them. Challenge assumptions; explain choices and trade-offs. Never substitute a polished first draft for engineering judgment.
- Prefer the smallest correct solution. Remove unnecessary code, duplicate paths and workaround layers; don't introduce speculative frameworks, abstractions or options. Correct root causes and turn recurring defects into regression tests, type checks or other guardrails.
- Preserve behavior and contracts unless approved scope explicitly authorizes a change. Avoid unrelated cleanup, rewrite churn, ornamental documents and repetitive comments.
- Use proportionate rigor. A docs typo is not a high-risk migration. High-risk data, network, secrets, model-cost, concurrency or security work needs negative tests, independent review and recovery analysis.

## 2. Work protocol

| Stage | Required result |
| --- | --- |
| Orient | Read state, authorized scope, actual branch/HEAD, working changes, dependency evidence, relevant docs and selected skills. |
| Understand | Establish baseline; reproduce bug or describe absent greenfield capability; read affected interfaces and constraints. |
| Clarify | Resolve material ambiguity with owner; define acceptance, non-goals, observable test seams and risk. Use glossary and decision register. |
| Plan | Narrow vertical outcome, explicit dependencies, affected contracts, verification and rollback. No approval inferred from draft specs. |
| Build | Implement the authorized scope on an isolated branch after dependency/ownership checks; small red/green cycles through public behavior; keep branch reviewable. |
| Verify | Fresh scoped checks, full applicable regression suite, actual runtime/browser evidence where needed; record failures and unavailable checks. |
| Review | Inspect requirements and engineering quality independently; fix or explicitly defer findings with owner. |
| Integrate | Review exact revision; authorized PR/merge only, confirm target integration; preserve colleague's work. |
| Handoff | Record evidence, risks, review and next authorized action in the scoped PR/handoff. |

Use the [TCT workflow](docs/tickets/README.md): one ticket, one PR, one demonstrable outcome. Eligible accepted OPEN tickets need no pre-claim or separate approval PR. Coordinate actual overlap through [parallel rules](docs/tickets/PARALLEL.md); claim, tests, review, fixes and closure are recorded in the same implementation PR. Agents need human direction. Production requires M0 go/no-go; upstream merge, deployment, paid calls and outreach require separate authorization.

## 3. Vertical slicing and system design

Deliver narrow tracer bullets through whichever layers are necessary (storage, domain, API, UI/CLI and tests). Every slice must have a demonstrable behavior or independently falsifiable feasibility result; a directory tree or collection of stub interfaces is not an outcome. Use dependency edges only for real prerequisites. Horizontal foundation work is exceptional: explain why a vertical path cannot proceed and what contract and test it establishes. Avoid implementing all schemas, all APIs and then all screens.

Maintain a local modular monolith and explicit seams unless accepted decisions change. The proposed boundaries are in [architecture](docs/05_architecture.md). Keep the generic runtime free of VSPH scoring, source details and UI concerns. Domain code owns business rules, discovery/audit normalization and evidence validation. Adapters isolate external systems; CLI/API invoke common application services. One source of truth for qualification, policy and persistent state. Prefer deep modules with small, useful interfaces over many tiny pass-through wrappers. Introduce interfaces for demonstrated variation (OpenAI/Ollama, sources) or important test seams, not hypothetical universality.

Use [glossary](docs/GLOSSARY.md) vocabulary in names and docs. Where an interface, durable state or policy choice matters, record context, alternatives, consequence, evidence and approval in [decision register](docs/14_DECISIONS.md); do not silently finalize a draft.

## 4. Coding standards

### Python and persistence

- Prefer clear typed Python, explicit dependencies, small cohesive modules, immutable configuration snapshots and typed validation at external boundaries. Avoid global mutable state, import-time I/O, broad exception swallowing, hidden side effects and unnecessary abstraction. Use meaningful domain exceptions and explicit error/status contracts.
- Keep async network work bounded; close sessions, files and browser contexts in finally/context managers. Avoid blocking the event loop, unbounded gather or nested retries. Enforce deadlines, cancellation, backoff, memory and byte limits. Use UTC internally; convert display timezone explicitly.
- Keep ORM/data access behind meaningful operations; migrations versioned, constraints explicit. Use transactions for related writes, stable idempotency keys, fencing/leases where required. No network operations inside long DB transactions. No destructive migrations/reset on user data; use isolated temporary databases and backup/restore tests.
- Preserve unknown, blocked, stale, untested and failed as separate typed states. Do not equate a missing value with zero, false, healthy or broken.

### React, TypeScript and API

- Proposed React/Vite/TS + FastAPI, not the CRM's Express/Prisma stack. Use actual manifests once established. Strict typing, validate wire data, semantic HTML, stable keys, derived state and appropriate component boundaries. Avoid any/unsafe casts to suppress errors; clean up effects, listeners, SSE streams and pending requests.
- API contracts explicit, additive when reasonable; document schema/error changes, pagination, ordering and status semantics. Use server-side authorization/policy validation, not UI gates. Return durable run ID for queued work; stream real persisted events and reconcile reconnects. Never fabricate progress.
- UI uses [product UX](docs/06_design.md) and the supplied [VSPH design system](DESIGN.md). Build workflows, not generic decorative dashboards. Avoid redundant cards, gratuitous animation, filler copy, invented metrics and nonfunctional controls. Use shared tokens/components after established. Check narrow/desktop layout, keyboard, focus, contrast, empty/loading/error/partial and cancellation states. Inspect actual browser output; no accessibility-compliance claim from automation alone.

## 5. Harness and intelligence invariants

The coding agent is distinct from the application's research agent. Implement the latter as a bounded, observable runtime, not unrestricted autonomy. Read [harness spec](docs/09_HARNESS.md), [audit](docs/08_WEBSITE_AUDIT.md), [discovery](docs/07_DISCOVERY.md), [data](docs/10_DATA.md).

- Trusted runtime, not LLM, owns permissions, budget, stop conditions and deterministic qualification. Typed actions and semantic validation before tool use. Treat source HTML and model outputs as untrusted. Never allow shell, arbitrary paths or outreach tools.
- Persist intent, results, checkpoint and event lineage; ambiguous external effects may be repeated only under explicit policy. Never promise exactly-once external requests/billing. Local effects must be idempotent. Distinguish operational state from research outcome and human review.
- One explicitly selected model/provider per run; only OpenAI BYOK and local Ollama initially. No silent paid/remote fallback. Test actual capabilities instead of assuming tool/vision/schema support. No provider keys in prompts, DB, browser storage or traces. Track actual/estimated/ambiguous usage honestly.
- Evidence claims must reference captured evidence for correct entity, version and time. Separate observation, inference and recommendation; unknown purchase intent stays unknown. Do not invent website findings, prospects, contacts, confidence or benchmark results.
- Use cheap deterministic discovery/screening before heavy browser/LLM work; measure resource use and added value. Local inference is not offline web discovery. Do not assume free search access or low-memory model suitability.
- Preserve reproducible evaluation inputs and configuration; compare baseline versus adaptive loop on same inputs where feasible. If reasoning adds no measured value, simplify it.

## 6. Security, privacy and external actions

Read [security](docs/12_SECURITY.md) for threat model and [operations](docs/13_OPERATIONS.md) for local lifecycle. Public repository: no real prospects, private company data, secrets, raw operational DBs, private screenshots or logs. Use synthetic fixtures and controlled transports.

Validate URL scheme, resolved IP, actual connection and redirects; enforce public-only egress for HTTP and browser subresources, separate local Ollama adapter. Treat browser active content as hostile. Bind local UI to loopback with Host/Origin/CSRF protections; protect artifact paths and CSV exports. Honor approved source policies, robots/terms, rate and quota restrictions. No bypassing access restrictions, intrusive scans, logins, form submission, real email, payment or unapproved cloud transfer. Public visibility does not confer reuse permission. Review source/license/privacy and retention before live tests. No live external activity merely to prove a unit test works.

Secrets use OS credential store/environment injection; never print config values. Do not disable verification/TLS checks to pass tests. Review dependencies, licenses, pinned versions, install scripts and vulnerability reachability. No forced upgrades, automatic tool installs or global settings changes without authorization.

## 7. Testing, debugging and evaluation

Agree public test seams in approved scope: domain functions, provider/tool adapter, durable job behavior, HTTP API, rendered user flow as applicable. Tests specify behavior and invariants using independent expected values; avoid tests tied to implementation trivia, tautologies, excessive mocks and snapshots that obscure correctness.

Use red → green → focused refactor; observe the red test fail for the intended reason, implement minimum behavior, run it green, then broader checks. For a bug, record environment/revision and exact expected/observed behavior, form falsifiable hypothesis, reproduce before patch, verify original symptom and adjacent regressions. If red/green impossible, document why and alternative evidence. Do not weaken tests or hide failures. Distinguish inherited failures.

High-risk negative tests: private network/redirect, prompt injection, blocked source, invalid model output, budget exhaustion, ambiguous usage, cancellation, crash between external call and commit, stale lease, deduplication, migration and restore, credential redaction. See [evaluation protocol](docs/11_EVALUATION.md); synthetic/recorded tests are not proof of live provider quality. Benchmark only with authorized inputs and compare against baseline; separate cost, precision, evidence coverage and speed. Do not tune held-out labels.

## 8. Verification matrix

Use the actual spike or application manifests and checked-in commands. The following are **applicable** gates, not passing results. Update from actual manifests and CI once authorized scaffolding lands.

| Area | Required evidence when applicable |
| --- | --- |
| Docs | Relative link targets, requirements/status consistency, scoped Git diff, no secrets or data |
| Python | Locked install, formatter/lint/type checks, focused pytest, full relevant regression; actual commands from pyproject/CI |
| Frontend | Locked install, type check/lint, Vitest and production build; actual package scripts |
| API/storage | Isolated temporary DB, migrations, schema contracts, integration tests and backup/restore |
| Harness/providers | Mocked adapter contracts, policy and fault-injection, cancellation/replay; authorized opt-in live tests separately |
| Audit/security | Controlled synthetic pages and network denial fixtures; bounded browser and artifact validation |
| UI | Playwright E2E, inspect screenshots and actual interaction, responsive/accessibility checks |
| Release | Exact tested revision, applicable CI and reviewer approval, documented rollback; no deployment implied |

Record PASS, FAIL, BLOCKED or NOT RUN with command, revision, result and reason. A skipped or unavailable check is not a pass. Read verification-before-completion before reporting completion; rerun fresh relevant checks, inspect exit status/output and diff. Do not infer runtime behavior from compile or CI alone. For docs-only changes, perform docs checks, not invented test runs.

## 9. Team Git and review

Organization main is the shared integration target. Sync, verify authorization/dependencies, coordinate path boundaries, work on a focused branch. Include tests, evidence and acceptance in one scoped PR. Coordinator acceptance of isolated standard-risk work is not independent review. High-risk security, data/migration, network, cost, concurrency or production-sensitive work requires distinct human review or explicitly documented narrow risk acceptance; technical checks remain mandatory. Human merges, no force push or direct shared-main implementation. Coordinate one writer per shared contract/migration. Follow the [shared-writer and contract rules](docs/tickets/PARALLEL.md); record owner and DONE (on merge) in the same PR; no standalone metadata PR.

## 10. Skills and anti-slop practice

Read relevant installed SKILL.md, not the entire future library. [AGENTS.md](AGENTS.md) routes tasks; [skill integration guide](docs/AGENT_INFRASTRUCTURE.md) records provenance and safe import. No execution of vendored scripts solely because they exist. Use discovery → domain vocabulary → spec → approved vertical scope → test-first implementation → standards/spec review → verification and handoff. Use user-invoked orchestration skills only with authorization. Use the TCT tracker; no duplicate issue system, old LEADS claims or new IDs without coordinator agreement. Keep skill tooling separate from app dependencies/bundles/test discovery. Do not blindly apply incompatible CRM, Next.js, PostgreSQL or deployment skills. No automatic installation.

At handoff report task/status, exact revision, changed files, relevant skills actually read, acceptance evidence, checks and limitations, reviewer status, decisions, remaining risks and next authorized action. Do not pad reports or make unsupported success claims. Improve this handbook only when real repeated failures or accepted architecture changes warrant it.
