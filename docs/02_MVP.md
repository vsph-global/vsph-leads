# VSPH Lead Intelligence — Minimum Viable Product

**Version:** 0.3 | **Status:** Discovery-first planning draft; detailed contracts pending review | **Date:** 2026-12-07  
[Documentation index](01_INDEX.md) · [PRD](03_PRD.md) · [TRD](04_TRD.md) · [Architecture](05_architecture.md)

## 1. Product hypothesis

A researcher using VSPH Lead Intelligence can identify businesses with objectively demonstrable website improvement needs faster and more consistently than manually searching and auditing websites, while retaining enough evidence for a human to decide whether to pursue an opportunity. The output is a research-qualified prospect, not a confirmed buyer or sales conversion. A technically poor website alone does not establish commercial demand.

The MVP is a standalone local discovery-first intelligence workspace, not a dashboard-only product, chat-only harness, CRM module, outreach automation or generic scraper. Overview and Discover are primary surfaces; chat is optional. A useful end-to-end workflow is more important than a broad catalog of partially working features.

## 2. Release goals and scope

| Capability | MVP commitment (proposed) |
| --- | --- |
| Campaigns | Configure location, industry, business size, service focus, target count, source policy, selected model and bounded budgets |
| Discovery | Search approved public sources, ingest seed lists/manual URLs and normalize candidate businesses; use at least one reliable permitted discovery adapter |
| Identity | Resolve official site and company identity; deduplicate; retain unresolved candidates and reasons |
| Screening | Cheap HTTP, HTML, metadata, HTTPS and basic usability checks before browser/model work |
| Audit | Reproducible public-page checks, responsive viewport inspection, sampled navigation and evidence capture; deeper performance/accessibility metrics when available |
| Research harness | Single bounded adaptive researcher, typed tools, policy enforcement, persistent job state, trace events, cancellation, error handling |
| Models | User-supplied OpenAI key or explicitly local Ollama model; model listing, connection checks, capability checks and explicit per-run selection |
| Opportunity analysis | Service mapping, separate website-health and opportunity estimates, evidence confidence, clear caveats |
| Contacts | Public professional contact roles and official business channels, source-backed and ranked by relevance; no fabricated emails |
| Review | Human can inspect findings, approve/reject/defer, add reasons and export |
| Operations | Local CLI, browser workspace, manual execution, durable recovery, CSV/JSON exports; basic scheduled runs once worker reliability is verified |
| Evaluation | Non-AI baseline, labeled fixtures, replay tests, measured relevance, evidence accuracy, cost and recovery |

### Explicit non-goals

- Autonomous email, messaging, form submission or automated outreach; CRM integration and sales pipeline management.
- Intrusive vulnerability testing, login-protected scraping, CAPTCHA bypass, paid data without explicit authorization or evasion of provider rules.
- Multi-agent coordination, unrestricted shell tools, arbitrary code execution, autonomous self-modification or a meta-harness.
- Hosted SaaS, public network binding, multi-user authentication, mandatory cloud services, extra model providers, Redis, distributed queues or a mandatory vector database.
- Desktop EXE and installer, continuous unattended discovery and hybrid model routing are later candidates, not launch requirements.
- A polished full design system, guaranteed website detection, guaranteed 20 leads per run or guaranteed zero-cost web coverage are not release promises.

## 3. Primary user journey

1. Open Overview or Discover; browse stored records without inference or provider availability.
2. Search existing intelligence, select a skill or open a campaign; choose industry, geography, size, service and source filters. Distinguish stored lookup from new research.
3. Preview effective campaign, source/model, budget and evidence requirements; explicitly start a bounded run after server preflight.
4. Discover/resolve/deduplicate candidates, screen cheaply, audit and investigate; display durable progress and partial results with honest states.
5. Browse ranked result cards (optional table); select a company to open adjacent detail without losing search context; inspect identity, audit, evidence, opportunity fit, coverage and contacts.
6. Refine, save, compare or explicitly draft further research. Optional chat explains scoped evidence and prepares validated drafts, never bypasses start.
7. Approve/reject/defer with notes, preview and export selected records. Purchase intent remains unknown absent evidence.
8. Cancel/recover/reconnect; browser close does not stop the worker. Preserve partial outputs and explicit stop reasons.

Core workflows must work without assistant or A2UI. See [skills](15_SKILLS.md), [workspace](16_DISCOVERY_WORKSPACE.md), [generative UI](17_GENERATIVE_UI.md) and [conversation](18_CONVERSATION.md).

## 4. Lead deliverable

Each result should contain: stable company identity and name; industry/location where known; official website or explicit unknown/not-discovered status; website audit timestamp and observed issues; evidence IDs and source links; relevant VSPH service; explanation of possible business value; uncertainty about budget, purchase intent and current contracts; public business contact information where found; separate audit, opportunity and confidence fields; qualification/review status; run and configuration references.

A fictional example: a manufacturer has reproducible mobile overflow and broken public product links. A possible opportunity is responsive catalog redevelopment. Evidence is a timestamped mobile audit, page URL and observed failures. Its purchase intent is unknown; an official enquiry channel and relevant marketing or owner role may be available. Do not label the business a confirmed customer.

## 5. Feasibility spike (M0)

Before building the entire application, implement a small CLI experiment using search(query), fetch_page(url) and save_evidence(source, content), a provider adapter, structured output, bounded loop and durable trace. Give it one company or domain and ask it to identify a potential web improvement opportunity. Compare the output against a deterministic audit. Use controlled fixtures first and a small permitted live sample second.

Exit criteria:
- One reproducible investigation completes with valid references and no unbounded loops.
- Both OpenAI and Ollama adapters can be tested using mocks; actual providers are tested where credentials/hardware allow.
- Missing, contradictory or blocked sources produce unknown/inconclusive results, not invented facts.
- Search access, inference latency, memory use and approximate costs are recorded.
- One deliberate interruption can resume from durable state.

## 6. Implementation milestones

| Milestone | Deliverable | Exit gate |
| --- | --- | --- |
| M0 | Research feasibility and tiny harness | Source/model/resource viability measured; unresolved risks logged |
| M1 | Deterministic discovery and identity | Seed and approved source ingestion, deduplication, evidence storage and baseline |
| M2 | Website audit | Fixture-backed screening, sampled browser audit, clear missing-data semantics |
| M3 | Durable harness and provider layer | Typed action validation, model limits, cancellation, checkpoints, replay and recovery |
| M4 | Qualification and contact research | Evidence-backed structured outputs, review and transparent scoring |
| M5 | Discovery-first web UI and exports | Dashboard, skill/search workspace, contextual details, review/export, run controls and settings; optional assistant/A2UI after feasibility |
| M6 | Pilot and hardening | Compare baseline vs agent, evaluate cost/resource usage, test packaging, schedule and safety |

These are capability gates; the [TCT backlog](tickets/README.md) maps narrow vertical slices to them without assigning owners or imposing global wave barriers. Work on vertical slices rather than creating every proposed module up front. Tests and evaluation fixtures begin at M0/M1, not after frontend completion.

## 7. Acceptance checklist

- [ ] A clean local install starts the application and creates/migrates storage.
- [ ] Manual campaign can run from discovery to reviewable output using approved sources.
- [ ] The same engine is accessible from CLI and UI without duplicate qualification logic.
- [ ] User can explicitly select OpenAI or Ollama; missing credentials or unsupported models fail clearly; no silent paid fallback.
- [ ] Each accepted research lead has verified identity, evidence-backed service fit and reviewable provenance; unknowns are visible.
- [ ] Audit findings are reproducible against fixtures and distinguish absent, failed, unavailable and not tested.
- [ ] No lead fabricated to meet target; report actual counts and termination reason.
- [ ] Duplicate discoveries and worker retries do not create duplicate company records.
- [ ] Worker restart, cancellation and browser disconnection behave as documented.
- [ ] Logs show model/tool actions, timings, errors, budgets and evidence without exposing secrets.
- [ ] Untrusted web content cannot override tool policies or access private network endpoints.
- [ ] CSV/JSON exports are accurate, safe and link to evidence; approved and unreviewed records are distinguishable.
- [ ] Baseline and agent results compared on a labeled sample; report precision, coverage, cost and limitations.
- [ ] Low-resource mode is evaluated on a representative Windows CPU-only machine; performance target remains open.

## 8. Pilot and release decision

Start with a small manually reviewed set across two or three sectors, then attempt a configurable 20-qualified-lead run as an experimental goal. Track discovered, rejected, inconclusive, duplicate and qualified counts separately. Review false positives and evidence gaps; tune policies only against a development set and retain a separate evaluation set. A pilot that cannot find enough valid opportunities should report that shortfall. Ship only after safety/recovery and quality gates are met; no numeric precision or throughput SLA is approved yet.


## 9. Detailed specification references (v0.2)

[Discovery](07_DISCOVERY.md), [website audits](08_WEBSITE_AUDIT.md), [harness](09_HARNESS.md), [data](10_DATA.md), [evaluation](11_EVALUATION.md), [security](12_SECURITY.md), [operations](13_OPERATIONS.md), [design](06_design.md) and [decision register](14_DECISIONS.md) elaborate the MVP requirements. The [TCT tracker](tickets/README.md) proposes vertical slices, real blockers and parallel work pairs; no owner claims or estimates are established. Backlog activation requires coordinator acceptance and integration. Optional assistant and A2UI do not block core release.

## 10. v0.3 UX acceptance

Search stored records without inference; preview skill-specific run before execution; switch result/card/table/detail without losing context; save/compare independently of approval; handle keyboard, narrow screens, empty/partial/blocked/error/stale states. Core search, evidence, review, cancel and export work without optional assistant/A2UI. No mandatory map, new model providers, unrestricted workflows or automatic outreach.
