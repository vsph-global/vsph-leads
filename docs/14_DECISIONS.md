# Architectural Decision Register and Open Questions

**Version:** 0.3 | **Status:** Draft decisions, awaiting review | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [Architecture](05_architecture.md)

## 1. Decision convention

Confirmed = explicitly established in project discussion. Proposed = recommended default pending review or evidence. Deferred = intentionally outside immediate scope, not rejected forever. Open = cannot responsibly decide without business approval or feasibility data. Documentation can be complete as a draft without claiming that every choice is finalized.

| ID | Decision | Status | Rationale / consequence |
| --- | --- | --- | --- |
| D-01 | Standalone, separate from VSPH CRM | Confirmed | Independent product, no coupling to CRM workflows |
| D-02 | Local execution and public web research | Confirmed | Operator controls host and data; discovery needs internet |
| D-03 | Small businesses and outdated/poor/missing websites first | Confirmed direction | Concrete service fit and measurable audit evidence |
| D-04 | OpenAI GPT BYOK and local Ollama only initially | Confirmed | Provider scope explicit; no extra providers |
| D-05 | Browser UI, independent CLI/worker | Proposed | Simpler packaging and observability than native EXE |
| D-06 | Deterministic outer campaign + bounded inner agent | Proposed | Balance adaptive research with control and reproducibility |
| D-07 | Minimal custom Python harness | Proposed | Learning and explicit authority; revisit framework if complexity warrants |
| D-08 | Single agent and composable typed tools | Proposed | Reduce coordination, context and cost |
| D-09 | SQLite + managed artifact files | Proposed | Local single-user persistence; revisit measured concurrency needs |
| D-10 | React/Vite + FastAPI | Proposed | No need for SSR/SEO; same engine via API/CLI |
| D-11 | HTTP-first, selective browser and optional Lighthouse | Proposed | Resource efficiency and measurable findings |
| D-12 | Source adapters, manual seeds and approved search | Proposed | Coverage, interchangeable providers and policy enforcement |
| D-13 | Evidence-backed qualification, separate health/fit/confidence | Proposed | Prevent poor website from implying buyer |
| D-14 | Human final review, no automated outreach | Proposed MVP boundary | Avoid unapproved external actions |
| D-15 | 20 qualified target configurable, not guarantee | Proposed | Pilot objective; partial results transparent |
| D-16 | Free-by-default, explicit paid API budgets | Proposed | No promise of unlimited free sources or zero hardware cost |
| D-17 | One model per run, no silent paid fallback | Proposed | Reproducibility and operator cost control |
| D-18 | Durable queue/checkpoints and traces | Proposed | Crash recovery and diagnosis |
| D-19 | No private data/credentials in public Git | Required | Both repositories are public |
| D-20 | Desktop packaging, hybrid routing, multi-agent and meta-harness | Deferred | Not justified before measured value |
| D-21 | Implementation sequencing and timing | Proposed sequence; timing open | M0–M6 dependency plan requested by owner; no individual execution approval |

## 2. Open decisions and validation

| ID | Question | Resolution evidence / owner |
| --- | --- | --- |
| O-01 | Exact VSPH services, target profiles, excluded businesses | Business owner validates catalogue and use cases |
| O-02 | Initial pilot geography and sectors | Business development prioritization |
| O-03 | Authorized discovery providers and data licenses | Terms/quotas/coverage review plus permitted feasibility sample |
| O-04 | Ollama model capability and 4 GB-class host support | Structured output/tool-use/RAM benchmarks |
| O-05 | Deep audit toolchain and measurement protocol | Repeatability and resource tests |
| O-06 | Opportunity rubric, thresholds and evidence freshness | Labeled review data; avoid arbitrary commercial predictions |
| O-07 | Contact and artifact collection/retention | Privacy/legal/source review and owner approval |
| O-08 | Concrete persistence schema, queue and API contracts | Technical review of transactions, cancellation, recovery and migration |
| O-09 | Scheduler, startup and packaging | OS lifecycle, missed-run and restore tests |
| O-10 | UI visual identity, navigation and MVP screen set | Operator feedback and design review |
| O-11 | Paid run budget, provider pricing and cost caps | Explicit operator limits and provider-side safeguards |
| O-12 | Evaluation thresholds and release readiness | Business approval and held-out comparison |
| O-13 | Confirm implementation phases, timelines and staffing | Review TCT backlog and actual eligibility; approve M0 and estimate after feasibility |

## 3. Revisit criteria

If the agent fails to improve relevance/evidence against deterministic baseline, simplify or disable adaptive loop. If low-memory host cannot run reliable local inference, offer explicit supported limitations or cloud selection, not silent fallback. If permitted free sources have poor coverage, present trade-offs and seek approval rather than bypassing access controls. If SQLite concurrency becomes a measured bottleneck, reassess process design/storage. If local single-user product requires collaboration, reassess auth/deployment/retention before exposing it to network. Design changes require corresponding PRD/TRD/acceptance updates.

## 4. Change control

For major decisions record date, context, alternatives, selected option, evidence, risks, affected requirement IDs and approval state. Do not rewrite historical decisions to hide uncertainty. The initial documentation baseline is version 0.1; v0.2 elaborates it using proposed defaults, not newly invented business approvals. No application code or benchmark evidence exists from these documentation commits.

## 5. v0.3 change record — 2026-12-07

Coordinator requested dashboard and Google Maps-inspired skill/search/result/detail UX with optional chat, and one documentation revision retiring previous tickets. Earlier campaign-first interaction superseded; existing local-first, website-first, evidence, provider and safety decisions retained. Existing technical proposals remain proposed.

| ID | Decision | Status / rationale |
| --- | --- | --- |
| D-22 | Discovery-first dashboard and skill/search/result/detail workspace; optional chat | Coordinator direction; details proposed. Core tasks need no chat. |
| D-23 | Versioned research skill registry, shared application preflight | Proposed; avoid duplicated pipelines or generated permissions. |
| D-24 | Contextual intelligence canvas and consolidated navigation; no mandatory map | Proposed; evidence-first space utilization. |
| D-25 | Fixed React with optional A2UI (1.0 candidate) | Proposed, feasibility-gated; no dependency selected. |
| D-26 | Preserve core harness, campaign worker, storage and provider scope | Existing decisions retained. |
| D-27 | Retire prior Markdown ticket system; defer replacement | Explicit coordinator direction; historical evidence in Git; effective on merge. No ticket for this revision. |
| D-28 | Progressive vertical frontend slices after M0 | Proposed; validate experience early without bypassing gate. |

Open: final routes and wireframes, skill taxonomy/permissions, durable workspace/collections/chat, A2UI SDK/renderer/model reliability, transport/action contracts, usability/accessibility, optional map licensing only if justified, new backlog and ownership. See [M0 feasibility](M0_FEASIBILITY.md) and [ticket reset](tickets/README.md). No production or live calls authorized.

## 6. TCT planning and coordination decision — 2026-12-07

| ID | Decision | Status / rationale |
| --- | --- | --- |
| D-29 | Replace LEADS with TCT-001 onward, one Markdown ticket per observable vertical slice or genuine gate | Coordinator direction; backlog proposed for acceptance on merge. No claims made by this planning change. |
| D-30 | One ticket, one PR; no mandatory pre-claim or separate claim/review/closure PR | Coordinator direction. Either developer can pick eligible unassigned work; signal actual intent informally, record owner and evidence in implementation PR. |
| D-31 | Feature-local vertical ownership, accepted public contracts and temporary shared-writer slot | Proposed implementation organization to minimize conflicts; exact paths must be verified, unavoidable central edits serialized in the same PR. No permanent backend/frontend split. |
| D-32 | Dependency-driven work frontier; optional chat/A2UI not core release blockers | Proposed schedule; work pairs advisory, do not wait unnecessarily. M0 go/no-go still mandatory. |

D-27's temporary reset is superseded by this new tracker after merge; old LEADS evidence remains historical. See [TCT workflow](tickets/README.md) and [parallel rules](tickets/PARALLEL.md). Exact dependencies and paths may be refined by genuine needs with coordinator agreement; do not treat this plan as implemented code. No live research, new dependencies, production readiness or automated merge authorized.
