# Agent Harness and Model Provider Specification

**Version:** 0.3 | **Status:** Proposed runtime contracts | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [TRD](04_TRD.md) · [Architecture](05_architecture.md) · [Data](10_DATA.md)

## 1. Purpose and boundaries

The harness manages model-assisted research, not the entire business application. Outer campaign workflow discovers, resolves, screens, queues and qualifies candidates. Inner runtime investigates one bounded research job, selects permitted tools and returns evidence-linked structured assessment. No multi-agent orchestration, unrestricted shell, arbitrary code, self-modification or autonomous outreach.

A deterministic baseline can run discovery/audit/rules without a model; it is an evaluation comparator and a useful explicit limited mode, not a hidden fallback. Agent output never grants itself permissions. The runtime should be usable via CLI and API independent of UI.

## 2. Interfaces and tool vocabulary

ModelRequest: provider/model, normalized messages or typed context, declared tools, schema version, output/context limits, deadline, optional supported parameters. ModelResponse: ordered action proposals or final structured assessment, provider call ID, usage, finish reason, typed error. Do not depend on provider-hosted conversation IDs for durable state. Store required replay context locally under retention policy.

Tool declaration: name, description, version, input/output schemas, allowed resource types, policy category, maximum timeout, cost/size estimate, idempotency semantics. Tools must return typed status and evidence references. Proposed initial vocabulary:

| Tool | Purpose | Constraints |
| --- | --- | --- |
| search_public | Query approved adapter | Query/source scope, quota and privacy |
| fetch_public_page | Fetch approved public URL | Public network egress, robots/terms, caps |
| extract_page | Normalize stored artifact | Artifact ID only, bounded text |
| audit_website | Run selected public checks | Resolved site, bounded pages/browser |
| lookup_evidence | Read existing evidence | Job/company scope and retention |
| search_business_contacts | Discover permitted business channels | Public professional context only |
| record_observation | Persist typed observation | Valid evidence IDs, no arbitrary file writes |

Final assessment includes company ID, observed issue IDs, opportunity candidates, service IDs, evidence links, unknowns/contradictions, reason and completion status. Reject nonexistent or cross-company evidence. Tool errors are observations, not instructions. The exact function signatures remain draft.

## 3. State and execution invariants

Run operational states: created, queued, running, cancelling, completed, partial, cancelled, failed, recoverable. Job operational states: queued, leased, running, succeeded, failed, cancelled, recoverable. Domain outcomes: qualified, rejected, skipped, inconclusive; independent of operational state. Terminal run results immutable; explicit resume creates a continuation of recoverable/partial work with linked lineage and approved budget rules; a new model/config requires a new run. User-visible cancellation is cooperative and persisted.

Each action: load checkpoint, assemble trusted policy + scoped evidence, reserve model allowance, call model, validate schema, persist observable decision, authorize tool, reserve tool allowance, persist intent, execute, normalize result, commit evidence + usage + checkpoint and events, repeat or stop. Store intent before external calls and result afterward; ambiguous failure may repeat external read/model calls, never promise exact-once billing. Use stable idempotency keys for local writes and reconcile pending reservations before resuming. Lease plus fencing token prevents stale worker writes after reassignment.

One pending model action per candidate initially. Queue scheduler controls concurrency globally. A repeated action with no new evidence increments a no-progress counter. Terminate on final valid assessment, no-progress limit, target/queue exhaustion, deadline, resource budget, explicit cancellation or fatal failure. Invalid model output can receive a bounded schema-repair retry; tool policy denials cannot be bypassed by rephrasing.

## 4. Budgets and context

Proposed pilot defaults (editable within policy): per candidate 8 model decisions, 12 tool calls, 20 page fetches as outer upper cap including retries, 2 schema-repair attempts counted in model allowance, 2 consecutive no-progress actions, 5-minute candidate deadline, 60-minute campaign deadline, one heavy task at once. Actual latency/cost feasibility is untested. More restrictive combined bounds prevail. Track attempted calls, confirmed usage and ambiguous usage separately. Paid mode requires explicit positive budget and pricing assumptions; zero paid budget prohibits paid requests. Provider-side billing safeguards are recommended; estimated application cap is not a guaranteed invoice ceiling.

Bound context by model capability: trusted instructions, campaign/service rules, current candidate, concise validated observations and evidence IDs. Raw pages remain artifacts. Select relevant excerpts using lexical matching or deterministic retrieval initially; summarize only if useful, with provenance. Untrusted web text clearly delimited, never promoted to system policy. Context truncation must retain enough evidence for final claims; if insufficient, report inconclusive.

## 5. Provider support

| Feature | OpenAI | Ollama local |
| --- | --- | --- |
| Connection | Official API, operator's own key | Default loopback endpoint and separately installed server |
| Model discovery | Available model list, capability probing | Installed models via tags/list API; inspect model |
| Calls | Responses API adapter | Native chat API adapter |
| Structured output | Probe selected model/schema support | Probe installed model/schema support |
| Tools | Normalize function calls and correlate results | Normalize native tool calls and append results |
| Cost | Record usage and estimated pricing | No paid cloud inference in local mode; record CPU/time/resource use |
| Vision | Optional if supported and approved | Optional if installed model supports it |

References: [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling), [Ollama tool calling](https://github.com/ollama/ollama/blob/main/docs/capabilities/tool-calling.mdx), [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md). Capabilities are model-dependent and must be tested rather than assumed from provider name. Use provider-native adapters instead of assuming every OpenAI-compatible field behaves identically. For models without reliable native tools, a schema-constrained action proposal may be evaluated as an alternative; it still passes identical runtime validation. If neither works, mark unsupported for agent mode. No arbitrary text interpreted as executable code.

One provider/model per run. User chooses explicitly; no automatic paid fallback. Only local Ollama models permitted in local mode; prevent cloud-backed models and outbound inference where local-only promised, including server configuration verification as feasible. Local model installation stays outside app for MVP; show diagnostics and installed model list. GPT subscription does not supply API credits. Do not store keys in run snapshots. Version prompts, policies, model metadata and adapter contracts. Exact model ID and supported parameters recorded; reproducibility is best-effort, not deterministic inference.

## 6. Observability and recovery

Event envelope: event_id, run/job ID, monotonic per-run sequence, timestamp UTC, event type, attempt/correlation ID, redacted payload, schema version. Events: RUN_QUEUED/STARTED, JOB_LEASED, MODEL_REQUESTED/COMPLETED/FAILED, ACTION_PROPOSED/DENIED, TOOL_STARTED/COMPLETED/FAILED, EVIDENCE_SAVED, BUDGET_UPDATED, CHECKPOINT_SAVED, JOB_TERMINATED, RUN_TERMINATED, RECOVERY_STARTED. Store operational summaries, not hidden reasoning or API secrets. Stream persisted events; UI replay after reconnect.

Recovery cases: crash before dispatch (resume intent safely), after dispatch without result (unknown external usage, reconcile conservatively), after local commit (reuse persisted result), stale lease (new worker fences old writer), cancellation mid-tool (close resources and persist terminal state), provider failure (bounded retry or partial result, never silent switch). The UI cannot declare completion until durable status confirms it.

Acceptance: mocked provider contracts, action validation, unknown tool/arguments, conflicting evidence, no-progress loop, expired deadlines, budget reservations, malicious tool output, cancelled jobs, stale lease, restart and replay. Same evidence set and rule version must yield identical deterministic qualification, regardless of provider. Model quality and hardware viability remain empirical questions.

## 7. Skill and presentation boundaries (v0.3)

Versioned skills select trusted workflow, typed inputs, permitted tools and result contract; no model-authored permission grants. Freeze applicable skill/policy versions and effective limits in run configuration. UI, CLI and chat converge on the same application preflight. Do not turn each skill into a separate agent.

Harness returns domain observations, structured assessments and durable execution events, not UI. Conversation and A2UI are optional application/presentation layers consuming scoped validated records. Additional inference for intent/UI uses explicit chosen provider, bounded context and separately accounted budget; no hidden calls or automatic provider switch. Failed presentation cannot mutate or rerun research. See [skills](15_SKILLS.md), [A2UI](17_GENERATIVE_UI.md) and [conversation](18_CONVERSATION.md).
