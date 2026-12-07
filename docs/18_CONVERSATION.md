# Optional Contextual Assistant — v0.3

**Status:** Proposed optional interaction; not a separate agent runtime. [Skills](15_SKILLS.md) · [Workspace](16_DISCOVERY_WORKSPACE.md) · [A2UI](17_GENERATIVE_UI.md)

## 1. Scope

Explain selected evidence, compare stored leads, refine search, identify gaps and draft a skill/campaign. Core discovery, audit inspection, review/export and operations do not require chat. No autonomous outreach, unbounded tools, hidden launches, approval decisions or new providers.

## 2. Context and intent

Show current scope (selected company/opportunities, query, run or collection); allow explicit changes. Resolve IDs server-side with evidence/version/time references and bounded context. Distinguish facts, inference and unknowns; do not fabricate source or purchase intent. User text cannot bypass policy, source restrictions or budgets; web text never instructs runtime.

Intents: stored lookup/filter (deterministic); explain/compare (canonical data with optional explicitly budgeted generation); draft research (typed skill inputs); unsupported/ambiguous (ask missing essential input or show no action). New investigation uses same preflight and explicit start as skill UI. No automatic lead approval, provider change or budget increase.

## 3. Lifecycle and persistence

Optional session/turn IDs, bounded messages/scoped refs/draft ID, timestamps, provider and metered usage; local state first, persist only after retention and migration approval. Separate assistant generation from durable run and presentation surface; closing chat doesn't cancel worker, retry never repeats start. Show citations and stale context; clear/close without deleting evidence. No private reasoning, keys, raw private artifacts or unapproved cloud transfer. Selected OpenAI/Ollama only, explicit caps, no fallback. Optional A2UI with conventional form/text fallback.

## 4. Verification

Synthetic context switching, cross-company isolation, ambiguity, stale/unknown, injection, denied tool/paid calls, invalid draft, duplicate confirmation, provider failure, local-only boundary, assistant disabled and fallback. Measure reference accuracy and task completion. Exact persistence and MVP enablement remain open.
