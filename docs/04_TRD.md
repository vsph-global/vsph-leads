# VSPH Lead Intelligence — Technical Requirements Document (TRD)

**Version:** 0.3 | **Status:** Discovery-first planning draft; detailed contracts pending review | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [MVP](02_MVP.md) · [PRD](03_PRD.md) · [Architecture](05_architecture.md)

## 1. Technical objectives and constraints

Local-first modular monolith with independent worker, CLI and local browser UI. All business state and artifacts reside locally by default. Internet is required to discover external sites and use cloud inference; local inference does not imply offline research. Initial focus is Windows, CPU-only and low memory; a 4 GB-class machine is a feasibility constraint, not an established supported minimum. Prefer bounded concurrency, HTTP-first extraction and on-demand browser sessions. No mandatory paid infrastructure. OpenAI cloud and Ollama local are the only initial model providers.

## 2. Proposed stack

| Layer | Candidate |
| --- | --- |
| Runtime / language | Python, custom minimal agent harness, asyncio where useful |
| Validation | Pydantic |
| HTTP / extraction | HTTPX, Trafilatura, BeautifulSoup as needed |
| Browser | Playwright Chromium; Lighthouse and axe-style checks if feasible |
| API | FastAPI REST + SSE |
| Frontend | React + Vite + TypeScript, Tailwind CSS, shadcn/ui |
| Database | SQLite, SQLAlchemy, Alembic |
| Model clients | OpenAI Python SDK (Responses API), Ollama Python SDK or HTTP |
| CLI | Typer |
| Secrets | OS credential store via Python Keyring; environment injection for tests/CLI |
| Scheduling | OS scheduler or lightweight application scheduler (decision pending) |
| Tests | Pytest, Vitest, Playwright E2E; GitHub Actions |
| Distribution | PowerShell launcher, static frontend served by FastAPI for eventual distribution |

Versions, lockfile format and exact libraries remain open. Avoid Docker service clusters, Redis, PostgreSQL and vector DB requirements initially. Evaluate alternatives only when justified by measured needs.

## 3. Runtime and contracts

TR-01: A run has an immutable configuration snapshot: campaign, model/provider, tool/policy versions, knowledge/rule versions, budget, timestamps, status and seed identifiers. Each candidate investigation is a durable independent job.
TR-02: Typed tools accept validated inputs and return normalized results. Tool descriptor includes name, schema, timeout, network permissions and cost category. Runtime executes only registered permitted functions, never arbitrary shell or code.
TR-03: The inner loop loads bounded context, calls the selected model, validates a structured decision, reserves budget, executes an allowed tool, persists normalized observation and evidence, updates state and repeats or terminates. The model proposes; deterministic runtime owns authority.
TR-04: Terminal outcomes include completed, partial/budget_exhausted, cancelled, failed and inconclusive at appropriate run/job level. Explicit stop reasons: target met, queue exhausted, deadline, action/token/page/cost limit, cancellation, fatal policy/provider failure or no-progress threshold.
TR-05: Persist tool attempts and completion with idempotency keys. External calls are at-least-once under ambiguous crashes, not exactly-once. Do not duplicate local evidence or entities on retries. Use transactions, bounded retries with backoff/jitter and job leases/heartbeats for stale work. Release or reconcile reservations on recovery.
TR-06: Cancellation is cooperative, with per-tool timeouts; interrupted browser/model operations release resources. No zombie work after terminal state. Pause/resume semantics beyond cancellation/restart are to be finalized.
TR-07: Run traces store observable decisions, action arguments (redacted), tool results/refs, durations, usage, state transitions and failures; do not require private model chain-of-thought. Monotonic per-run event sequence supports replay.

Illustrative interfaces (not final code):

```python
class ModelProvider(Protocol):
    async def generate(self, request: ModelRequest) -> ModelResponse: ...
    async def list_models(self) -> list[ModelInfo]: ...
    async def health_check(self) -> ProviderHealth: ...
    async def get_capabilities(self, model: str) -> ModelCapabilities: ...

class DiscoveryProvider(Protocol):
    async def search(self, query: SearchQuery) -> SearchResult: ...

class Tool(Protocol):
    async def execute(self, request: ToolRequest) -> ToolResult: ...
```

ModelRequest includes bounded messages, tool schemas, selected model and output constraints. ModelResponse includes tool calls or structured final decision, usage if available, finish reason and normalized provider errors. ToolResult includes status, observations, evidence refs, timings and typed failures. All untrusted model output must be schema-validated and checked against run policy.

## 4. Model provider requirements

- OpenAI: user supplies own API key; list accessible models, filter/test support for needed structured output/tool use; use official API. API usage is separately billed from ChatGPT subscription.
- Ollama: local default endpoint http://127.0.0.1:11434; list installed models using /api/tags, inspect capabilities when available, test connectivity and required output schema. Model installation is external initially; example command: ollama pull qwen3:1.7b (illustrative candidate, not approved default).
- One selected provider/model per V1 run; no silent cloud fallback, no extra providers. Hybrid routing is deferred and must require explicit authorization.
- Local mode cannot send VSPH knowledge to cloud model APIs. Public search queries still go to search providers; avoid sending confidential context in queries.
- Model capability matrix records tool calling, structured output, context size and optional vision. Capability metadata may be incomplete, so probe behavior. Unsupported tools/vision are clearly unavailable; deterministic audit continues where useful.
- Evaluate small quantized models (roughly 0.5–2B as candidate range) on low-memory hardware; do not claim acceptable quality or memory until measured. Configurable context (e.g. 2K/4K/8K where supported), bounded output, truncation by relevance with provenance retained.
- Track request/token counts and available provider usage; paid-run cost is an estimate with pricing version, conservative reservation and allowance for provider ambiguity. Hard provider billing ceilings require provider-side controls; application estimates alone cannot guarantee a bill.
- API keys are stored in OS keyring or explicit environment variables, never plaintext in SQLite or browser storage; key unavailable is a clear configuration error. Local endpoint configuration is separate from crawler network rules; local-only mode rejects remote Ollama endpoints unless explicitly supported/approved in future.

## 5. Discovery, crawling and auditing

TR-08: Discovery adapters normalize source/query/result URL, title, snippet, timestamp, provider status and quotas. At least one permitted reliable source is an MVP gate. Search provider selection and free coverage are unresolved; no promise of unrestricted free search. Seed import works independently.
TR-09: Resolve business identity using canonicalized URLs, normalized domain, name/location and source evidence. Do not blindly merge shared domains, franchises or similarly named companies.
TR-10: HTTP-first crawling uses explicit user agent, timeouts, content-type/size limits, redirect caps, rate/concurrency per host, retry rules, caching, robots/site policy and source-specific restrictions. Browser fallback only when needed and permitted. Do not bypass blocked access or authentication.
TR-11: Prevent SSRF: allow only approved http(s) public destinations for crawler/browser; reject loopback, private/link-local/reserved addresses and local protocols; revalidate redirects/DNS and enforce network egress restrictions including browser subresources; provider-local endpoint allowed only via dedicated configured adapter.
TR-12: Audit stages: cheap HTTP/HTML/TLS screen, then selected public-page browser audit with desktop/mobile viewports, sampled links and optional lab performance/accessibility. Record raw metric, check status, URL, tool/version, viewport and timestamps. Never submit forms, log in, brute-force or test vulnerabilities. Do not mistake blocked content for site failure.
TR-13: Evidence store retains source URL, retrieval/publication date where known, excerpt, capture hash, artifact reference, tool metadata and trust/verification status. Avoid retaining unnecessary personal data or excessive copies. Store artifacts atomically; use hashes for integrity and deduplication, not truth.
TR-14: Public contact discovery prioritizes roles/business channels; use source references, confidence, last verified and explicit unknowns. No guessing or intrusive validation. Respect source policies and retention/deletion obligations.

## 6. Persistence model (conceptual)

| Entity | Key fields / relations |
| --- | --- |
| Campaign | id, name, target filters, defaults, created/updated |
| Run | id, campaign_id, frozen config, provider/model, status, budget counters, stop reason |
| ResearchJob | id, run_id, company/candidate_id, state, attempt, lease, checkpoint |
| Company | id, canonical identity, name, normalized domain, location/industry, verification status |
| CompanyAlias / Discovery | candidate identity, company_id nullable, source, query, run_id |
| Website | company_id, URL, identity/status, observed_at |
| Audit | website/company_id, run_id, tools/versions, coverage, captured_at |
| AuditFinding | audit_id, check_id, measured value, severity, status, evidence links |
| Signal | company_id, type, event/retrieval date, confidence, evidence links |
| Evidence | id, source_url, excerpt, content hash, metadata, artifact_id |
| Artifact | id, relative path, content hash, type/size, created_at |
| Opportunity | company_id, run_id, service, rationale, components, score, confidence, state |
| Contact | company_id, role, public channel/profile, source, verification and freshness |
| Review | opportunity_id, disposition, reason, timestamp |
| RunEvent / ToolAttempt | run/job id, sequence/idempotency key, timing, usage, result refs |
| KnowledgeVersion / PolicyVersion | version, content digest, effective configuration |
| ProviderSettings | provider, model, endpoint, nonsecret configuration, secret reference |

Use foreign keys, migrations, UTC timestamps, explicit status enums and unique constraints for stable identities/attempt keys. Use join tables for many-to-many evidence relationships. SQLite WAL and busy timeout are candidates; serialize critical writes and bound worker concurrency. Avoid long transactions during network requests. Store large artifacts outside DB under managed local data directory; validate relative paths and reconcile orphan artifacts after failure. Preserve historical evidence/reviews, not silent overwrites. Define retention, backups, deletion and schema migration tests before pilot.

## 7. API and CLI (proposed contracts)

REST endpoints: GET/POST /campaigns; GET/PATCH /campaigns/{id}; POST /campaigns/{id}/runs; GET /runs and /runs/{id}; POST /runs/{id}/cancel and /resume; GET /runs/{id}/events (SSE, replay from event ID); GET /companies, /companies/{id}; GET /audits/{id}; GET /opportunities, /opportunities/{id}; POST /opportunities/{id}/reviews; GET /evidence/{id}; GET /contacts; GET/POST /knowledge versions; GET/POST /sources configuration; GET /providers; GET /providers/{id}/models; POST /providers/{id}/test; PUT /providers/{id}/settings; POST /exports. Exact routes, pagination, DTOs and API version are Round 02 work.

Long research runs are queued, return run IDs promptly (e.g. 202), and are executed by the independent worker. SSE carries durable events, not sole state; reconnect from last event ID and reconcile with current run status. API errors have machine-readable code, human explanation and correlation ID. Validate input and cap query/export sizes. Review/export operations do not call the model.

CLI candidates: vsph-leads init; providers list/test; campaign create/import; run start/status/cancel/resume; audit domain; export; worker; evaluate. CLI uses the same application services, policy and persistence as HTTP. No second implementation of qualification.

## 8. Security and data governance

Bind API/UI to loopback; serve same-origin static assets in distribution or strict development CORS. Validate Origin/Host, use CSRF protection or local session token for state-changing requests, prevent DNS rebinding; loopback alone is insufficient. No exposed LAN mode by default. Never return credentials after setting them, redact logs/traces and keep secrets out of prompts, exports, CI and Git. Do not use scraped HTML as trusted UI; sanitize/escape content, disallow active content in artifact previews. Prevent CSV formula injection; restrict file paths, network destinations, response sizes and resource use.

Prompt injection: retrieved text is data, not instructions; only trusted campaign/policy defines actions. Tools are allowlisted, argument validated and network constrained. Models cannot change budgets, access credentials, perform arbitrary execution, write arbitrary paths or contact prospects. Cloud runs explicitly disclose which business context leaves machine; local-only policy applies to inference and private context. Data collection must respect site rules, applicable law, privacy and source licenses; review retention and deletion procedures before live operations.

## 9. Operational requirements

Windows launcher checks prerequisites, migrations, provider health and worker/API status, reports actual errors, opens local UI if requested. A built Vite frontend can be served by FastAPI to avoid separate Node runtime for end users; development may use Vite and API ports separately. Browser close does not cancel worker. Host shutdown stops processing; resume from checkpoints on restart, not background work while powered off. Scheduling policy, timezone, overlap/missed-run behavior and host uptime need definition. Backups must capture consistent SQLite snapshot plus artifact manifest; verify restore. Config files contain nonsecret defaults; ignore data and credentials in Git.

## 10. Quality requirements and verification

| Requirement | Verification |
| --- | --- |
| Typed deterministic domain rules | Unit tests: normalization, scoring, policy, budget, schemas |
| Durable execution | Fault injection: crash before/after tool, DB failure, lease expiry, cancel/restart |
| Provider abstraction | Mock OpenAI/Ollama fixtures, tool/schema failures, rate limits and capability probes; optional credentialed smoke tests |
| Audit repeatability | Local synthetic web fixtures: mobile overflow, broken links, blocked/missing site, redirects, slow pages |
| Source safety | SSRF/private IP/redirect/DNS tests, prompt injection, rate limits, malformed responses, oversized pages |
| API/UI | Integration tests, SSE reconnect, campaign/run/review/settings/export E2E |
| Data integrity | Migrations, dedup/idempotency, backup/restore, deletion, artifact hashes |
| Resource use | CPU/RAM/elapsed time on representative low-memory Windows; one heavy browser/model task at a time as provisional default |
| Evidence quality | Labeled claim verification, false positives, missing/contradictory source handling |
| Release hygiene | Lint, type checks, test suite, frontend build, secret scan and synthetic fixtures in CI |

CI should not depend on uncontrolled external websites or paid credentials by default. Live evaluation is separate and documented. Compare deterministic baseline against the agent with identical inputs and budgets where feasible; track precision, evidence coverage, model calls, tokens, cost, runtime, memory and termination reason. Define numerical acceptance thresholds after initial baseline.

## 11. Open technical decisions

Source provider/terms/free quotas and geographic coverage; browser audit tooling installation and memory budget; actual local model selection; exact model capability schemas; API pricing/version source; queue and scheduler implementation; checkpoint granularity; normalized error taxonomy; retention and artifact limits; scoring unknowns and calibration; database schema, migration strategy, API versioning; OS compatibility; packaging; test corpus and target metrics. None is silently locked by this draft.


## 12. Expanded technical contracts (v0.2)

The detailed drafts in [Discovery](07_DISCOVERY.md), [Website Audit](08_WEBSITE_AUDIT.md), [Harness](09_HARNESS.md), [Data](10_DATA.md), [Evaluation](11_EVALUATION.md), [Security](12_SECURITY.md) and [Operations](13_OPERATIONS.md) elaborate source policies, check IDs, normalized model/tool contracts, operational state versus domain outcome, database/evidence relationships, test matrices, threat controls and local lifecycle. They refine provisional examples; no dependency/version, source vendor, budget, performance SLA or production readiness is finalized. [Decision register](14_DECISIONS.md) is authoritative for decision status.

## v0.3 discovery and presentation contracts (proposed)

Existing stack and domain API retained; modules in modular monolith, not separate services. See [skills](15_SKILLS.md), [workspace](16_DISCOVERY_WORKSPACE.md), [A2UI](17_GENERATIVE_UI.md), [conversation](18_CONVERSATION.md).

| Contract | Responsibility |
| --- | --- |
| SkillDefinition / SkillInvocationDraft | Versioned ID, typed inputs/output, policy/tool references, caps and preview; no generated permissions. |
| SearchQuery / ResultPage | Bounded stored lookup, facets, sort, pagination cursor, as-of scope, stable IDs and explicit unknowns. |
| RunDraft / preflight | Effective policy, provider/source and limits; server revalidates at explicit start using existing campaign service. |
| WorkspaceSelection / Collection | Query/selection/view and optional saved membership; no duplicate canonical data. |
| AssistantTurn / PresentationSurface | Scoped references and bounded messages; separate from durable execution events. |

Candidate routes (not frozen): GET /skills, GET /search (or extend company/opportunity filters), POST /run-drafts/preview, existing campaign run start, collection membership routes, optional conversation turns and scoped presentation stream. Reuse review/export/cancel APIs. Read calls do not start runs/inference. Stable bounded pagination and stale scope handling. Durable SSE is authoritative; presentation messages are separately versioned and validated. Server enforces Host/Origin/CSRF, scope, budget and confirmation. Invalid generated UI falls back deterministically. Pin A2UI SDK/renderer only after compatibility/security/resource tests against selected OpenAI/Ollama; no Gemini requirement.
