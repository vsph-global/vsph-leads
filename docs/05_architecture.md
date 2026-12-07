# VSPH Lead Intelligence — System Architecture

**Version:** 0.3 | **Status:** Discovery-first planning draft; detailed contracts pending review | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [PRD](03_PRD.md) · [TRD](04_TRD.md) · [MVP](02_MVP.md)

## 1. Architectural philosophy

Build an intelligence application containing an agent harness, not a generic autonomous agent searching for a problem. Ordinary code owns predictable operations and business rules; a model reasons about unstructured evidence and selects bounded follow-up research. The harness owns execution authority, tool validation, context, limits, recovery and traces. Website audits, qualification and contact rules belong to the domain, not the generic runtime.

A traditional scraper is cheap and reproducible but limited at adapting to uncertain evidence. Fully autonomous agents can explore freely but introduce cost, security and debugging risks. Hybrid architecture uses deterministic discovery and audit around a bounded adaptive research loop. Start with one agent and composable tools/skills; multiple agents, self-improvement and arbitrary shell execution are not necessary for this workload.

## 2. System context and deployment

```mermaid
flowchart TD
  U[Local operator] --> UI[React browser workspace]
  U --> CLI[Typer CLI]
  subgraph Local machine
    UI --> API[FastAPI REST and SSE]
    API --> APP[Application services]
    CLI --> APP
    APP --> Q[Durable job queue]
    Q --> W[Research worker]
    W --> WF[Campaign workflow]
    WF --> H[Bounded agent harness]
    WF --> D[Discovery and audit services]
    H --> T[Typed tool registry]
    T --> D
    H --> M[Model provider interface]
    M --> OLL[Local Ollama]
    APP --> DB[(SQLite)]
    W --> DB
    D --> ART[Local evidence artifacts]
    W --> ART
    M --> K[OS secret store]
  end
  D --> WEB[Permitted public web and search sources]
  M --> OA[OpenAI cloud API]
```

Single host, modular monolith: one domain codebase, process separation for web API and worker, local storage. CLI calls same application services. Browser can disconnect without losing run progress. Local models require installed Ollama; cloud model calls are optional and explicit. Browser UI is not internet-hosted. Development may have separate Vite/FastAPI processes; packaged release can serve static UI from FastAPI. Desktop packaging can later wrap the same service rather than rewrite engine.

## 3. Two-loop architecture

```mermaid
flowchart TD
  C[Campaign configuration and knowledge] --> DISC[Discover candidates]
  DISC --> ID[Resolve identity and deduplicate]
  ID --> SCREEN[Lightweight screen]
  SCREEN --> G{Promising or needs research?}
  G -->|No| SKIP[Record skip or rejection]
  G -->|Yes| Q[Enqueue candidate research]
  subgraph Inner agent loop
    Q --> CTX[Load bounded context]
    CTX --> MODEL[Select next permitted action or final assessment]
    MODEL --> P{Policy and budget valid?}
    P -->|Yes| TOOL[Execute typed tool]
    TOOL --> OBS[Persist observation and checkpoint]
    OBS --> GAP{Need more evidence?}
    GAP -->|Yes| CTX
    GAP -->|No| OUT[Structured assessment]
    MODEL -->|Final| OUT
    P -->|No| OUT
  end
  OUT --> VALID[Validate claims and evidence]
  VALID --> QUAL[Deterministic qualification and scoring]
  QUAL --> CONTACT[Public contact research as needed]
  CONTACT --> STORE[Persist opportunities and events]
  STORE --> NEXT{Target or limit reached?}
  NEXT -->|No| Q
  NEXT -->|Yes| REPORT[Report and human review]
  SKIP --> NEXT
```

Diagram is conceptual: actual scheduling can interleave candidates and perform deeper audits/contact research as permitted tools. Outer workflow owns candidate discovery, identity, filtering, queue, global budget, qualification and completion. Inner loop handles focused research for one company: identify gaps, choose search/fetch/audit tools, interpret observations and return a structured assessment. Outer loop is not a meta-harness: it executes a campaign, not optimizes the runtime itself.

### Example trace (synthetic)

1. RUN_STARTED — selected campaign/model and budget snapshot persisted.
2. CANDIDATE_DISCOVERED — public directory record, normalized identity.
3. AUDIT_COMPLETED — reproducible mobile overflow and broken sampled public links.
4. MODEL_DECISION — investigate business services and customer enquiry context.
5. TOOL_CALL/TOOL_RESULT — fetch public company page, persist source reference.
6. EVIDENCE_GAP — no explicit procurement evidence; purchase intent unknown.
7. STOPPED — budget or sufficient evidence reached; structured rationale returned.
8. QUALIFICATION_COMPLETED — policy/score evaluated, review pending.
9. RESULT_PERSISTED — evidence, contact roles/channels, timings and outcome committed.

## 4. Components and boundaries

| Module | Responsibilities | Must not own |
| --- | --- | --- |
| Application/workflows | Campaign lifecycle, durable queue, discovery ordering, review/export | Provider-specific model protocol |
| Harness | Run loop, action validation, tool registry, context limits, policy/budgets, traces, checkpoints | VSPH-specific scoring rules |
| Providers | Normalize OpenAI and Ollama requests/results, capability checks, usage | Lead decisions or arbitrary web actions |
| Discovery | Approved source adapters, result normalization, caching, rate policies | Commercial conclusions |
| Identity | Normalize/resolve business, domain aliases, duplicate prevention | Guessing identities from name alone |
| Website audit | HTTP screen, browser checks, performance/accessibility, metrics and artifacts | Purchase intent or security exploitation |
| Research | Domain-specific skills/prompts, evidence-gap analysis, contact discovery | Tool permissions or secret access |
| Qualification | Deterministic eligibility gates, score components and review dispositions | Direct provider calls |
| Knowledge | Versioned services, profiles, signals, exclusions, qualification policy | Runtime instructions from websites |
| Storage | Repositories, transactions, migrations, artifact integrity, queue state | Business inference |
| Evaluation | Labeled fixtures, replay, baseline comparisons and metrics | Tuning against held-out test results |
| API/UI/CLI | Interaction, configuration, visualization, export, operator feedback | Duplicating business logic |

Dependency direction: UI/CLI → application → domain/harness interfaces → concrete adapters and persistence via composition. Harness depends on typed abstractions rather than domain specifics; VSPH tools are registered by composition root. Domain is testable without an LLM or running browser.

## 5. Agent execution lifecycle

```text
initialize run and job with frozen configuration
while job is active:
    reconcile checkpoint and cancellation
    assemble trusted policy + bounded evidence context
    check/reserve model budget
    ask configured model for typed next action or final assessment
    validate response and record observable decision
    if final: validate evidence and finish or mark inconclusive
    otherwise:
        check tool schema, permission, network policy and remaining budget
        persist attempt and idempotency key
        execute with timeout and bounded retries
        normalize and persist observations/evidence
        checkpoint state and update usage
    stop if deadline, no progress, cancellation or limits reached
return structured result with explicit stop reason and uncertainty
```

Run states (proposed): created → queued → running → completed/partial/failed/cancelled; interrupted jobs can become recoverable and resume. Candidate jobs additionally express skipped, qualified, rejected or inconclusive as domain outcomes; keep operational state separate from research outcome. Never rely on conversation history alone as durable state. Durable event log, checkpoints and artifacts support replay and debugging. No exact-once guarantee for external HTTP/model calls; local persistence is idempotent.

Context consists of trusted policies, campaign intent, verified candidate info, bounded evidence excerpts and tool results. Store raw sources separately. Prioritize relevant evidence, retain source IDs and conflicting observations, compact only when needed. No free-form unrestricted browsing, arbitrary code or self-modifying policy.

## 6. Website intelligence subsystem

```mermaid
flowchart LR
  A[Company and possible domain] --> B[Verify identity]
  B --> C[HTTP and HTML screening]
  C --> D[Prioritize]
  D --> E[Bounded public browser audit]
  E --> F[Normalized findings]
  F --> G[Agent interprets service fit]
  G --> H[Evidence validator]
  H --> I[Qualification]
```

Cheap stage measures response, HTTPS and metadata; deep stage samples navigation, desktop/mobile layout, accessibility and lab performance. Browser fallback and optional vision are capability-gated and resource bounded. Technical evidence is captured with timestamp/version/viewport. Model may explain commercial relevance but cannot invent measurements or override observed failures. Unknown official domain is distinct from missing website; blocked site is distinct from broken site. No form submissions or intrusive security testing.

## 7. Data and model pathways

Knowledge directory proposal: company_profile.md, services.yaml, ideal_customer_profiles.yaml, business_signals.yaml, qualification_rules.yaml, exclusions.yaml, case_studies/ (private operational content local, only synthetic templates in public Git). Snapshot knowledge/policy versions per run for reproducibility.

Storage: SQLite for entities, jobs, run events, relationships, feedback and usage. Local content-addressed artifact files for bounded page excerpts, screenshots, audit output. Each opportunity links to company, run, score version and evidence. Multiple audits over time retain history. Contact and evidence provenance preserved; deletion and retention tracked. TRD defines conceptual schema.

Provider gateway: one normalized ModelProvider interface, OpenAI adapter via official Responses API and Ollama adapter via local HTTP/SDK. Model capabilities vary; probe required features. Selected provider is frozen per run; hybrid routing and paid fallback are not automatic. Secrets never enter prompts. API usage metered; local inference consumes CPU/RAM. Search uses independent adapters: a model provider is not a substitute for reliable discovery access.

## 8. Failure and trust boundaries

| Failure | Response |
| --- | --- |
| Search quota/blocked source | Respect policy; record partial result, permitted alternate source or stop |
| Ambiguous company | Keep unresolved; do not qualify |
| Website unavailable | Retry within policy; label unavailable/unknown, not necessarily broken |
| Unsupported model output | Schema validation, bounded retry, inconclusive if still invalid |
| Model provider unavailable | Stop or retry selected provider only; no silent paid fallback |
| Budget exhausted | Persist partial results and explicit stop reason |
| Crash mid-tool | Reconcile attempt, repeat only if safe and budget allows, deduplicate local writes |
| Browser close/stream disconnect | Worker continues, UI replays durable events |
| Host shutdown | Execution stops; recover checkpoints at restart |
| Malicious website content | Treat as untrusted, prevent policy modification and secret exposure |
| Private network URL/redirect | Deny through crawler and browser network enforcement |
| DB/artifact error | Roll back or reconcile orphan artifacts; surface failure |

Boundary: local web interface is a trusted operator surface only with local session/origin protections; all external content is untrusted. Tool permissions and network rules enforced in code. Remote inference receives only explicitly permitted data. Logs and exported content sanitized, secrets remain in OS credential store. Full security design in TRD.

## 9. Proposed repository layout

```text
vsph-leads/
  docs/
  src/vsph_leads/
    harness/       # runtime, state, tools, policies, events
    providers/     # base, OpenAI, Ollama, capability checks
    discovery/     # source adapters and normalization
    identity/      # company and URL resolution
    audit/         # screening, browser, checks, artifacts
    research/      # domain skills and prompts
    qualification/ # gates, scoring, contact ranking
    knowledge/     # schemas and versioned loaders
    storage/       # repositories, migrations, durable queue
    workflows/     # campaigns and application services
    api/           # FastAPI and SSE
    cli.py
  frontend/        # React/Vite TypeScript
  knowledge/       # synthetic/public templates only
  config/          # nonsecret example settings
  evals/
  tests/
  scripts/
  pyproject.toml
  README.md
```

This is a directional layout, not an instruction to scaffold every directory. Build vertical slices, extract modules when responsibilities justify them.

## 10. Alternatives and decisions

| Decision | Rationale | Revisit trigger |
| --- | --- | --- |
| Custom minimal harness vs LangGraph/SDK | Learn core runtime, avoid framework overhead and retain provider control | State/recovery complexity exceeds maintainable custom implementation |
| Deterministic outer workflow + inner bounded agent | Predictable discovery, policy and cost; adaptive evidence research | Baseline shows no value from agent or discovery needs more adaptive search |
| Single agent | Avoid coordination overhead and duplicated context | Benchmarks show benefit from specialization/parallel agents |
| Modular monolith | Single-user local workflow, easy debugging | Real distributed/multi-user demand |
| SQLite + files | Lightweight local persistence | Measured write/concurrency limits or central service requirement |
| React/Vite vs Next.js | No SEO/SSR needed; FastAPI already backend; static packaging | New deployment requirements |
| Local web vs EXE | Simpler development/updates; optional wrapper later | Distribution demands installer |
| OpenAI and Ollama only | Explicit project scope; provider choice | Approved future provider requirement |
| HTTP first, browser selectively | Reduce time/RAM and requests | Measured coverage requires more rendering |
| No meta-harness initially | Focus on lead quality, not automatic optimization | Stable benchmarks and feedback enable controlled optimization |

Open decisions: source access and provider, exact state machine/checkpoint transaction boundaries, audit toolchain, concurrency and memory limits, evaluation corpus and thresholds, score calibration, packaging, scheduler and retention. Architectural examples are hypotheses awaiting Round 02 implementation experiments.

## 11. Research references and limits

OpenAI Agents SDK demonstrates model/tool loops; Anthropic separates workflow and agent patterns and emphasizes durable execution; Local Deep Researcher implements query → research → summarize → reflect → repeat; GPT Researcher demonstrates parallel question decomposition; Meta-Harness explores optimization and trace/evaluation concepts. These motivate design choices, not proof of runtime performance. See [index references](01_INDEX.md#6-reference-reading). No comparative benchmarking of these projects has been completed for VSPH.


## 12. Focused architecture specifications (v0.2)

[Harness](09_HARNESS.md) refines the state machines, budgets and normalized tool/provider interfaces; [Data](10_DATA.md) clarifies identity, provenance and score semantics; [Discovery](07_DISCOVERY.md) and [Website Audit](08_WEBSITE_AUDIT.md) define domain boundaries; [Security](12_SECURITY.md) and [Operations](13_OPERATIONS.md) define trust and local deployment constraints; [Evaluation](11_EVALUATION.md) defines comparisons that determine whether the architecture is justified. See [Decision register](14_DECISIONS.md) for status. No implementation plan or final performance claim is made.

## 13. Discovery-first composition (v0.3)

```mermaid
flowchart TD
  U[Overview / Discover / Collections / Runs] --> Q[Search and application services]
  S[Skill launcher] --> R[Versioned skill registry]
  C[Optional assistant] --> R
  C --> P[Optional validated A2UI presentation]
  P --> U
  R --> Q
  Q --> W[Durable campaign workflow and worker]
  W --> H[Bounded research harness]
  W --> T[Discovery / identity / audit / qualification / contacts]
  H --> T
  Q --> D[(SQLite and artifacts)]
  W --> D
```

React owns navigation, view state and conventional results/details. Stored lookup is deterministic; skill and chat entry points share validated draft/preflight/explicit start. Outer workflow still owns candidate lifecycle and budgets; inner harness investigates one bounded candidate. Presentation consumes trusted DTOs and cannot change facts, permissions, score, review or run outcome.

Optional A2UI adapter at API/presentation boundary, not generic harness. Server validates catalog/protocol and business references; renderer uses allowlisted components; events map to typed application actions with server revalidation. Separate ephemeral presentation stream from durable run SSE. Optional conversation is bounded application context, not another autonomous agent or distributed service. Static fallback, same providers/database/local-first deployment, no mandatory map. Introduce incrementally through vertical slices, not speculative scaffolds. Exact schemas and dependency selection pending feasibility. See [A2UI](17_GENERATIVE_UI.md) and [conversation](18_CONVERSATION.md).
