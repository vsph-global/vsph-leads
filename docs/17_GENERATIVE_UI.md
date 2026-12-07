# Generative UI — v0.3

**Status:** A2UI feasibility proposal; no dependency selected or implemented. [TRD](04_TRD.md) · [Security](12_SECURITY.md) · [Evaluation](11_EVALUATION.md)

## 1. Why and where

Google's A2UI 1.0 is an open protocol for declarative agent-generated UI. Official agent SDKs and React renderer are relevant to our Python/React stack. The server and renderer agree on trusted component/function catalogs; a catalog-derived skill instructs the model how to compose surfaces. A2UI is not a model provider, crawler, permission system or replacement harness.

References reviewed 2026-12-07: [A2UI 1.0 announcement](https://developers.googleblog.com/en/a2ui-10-build-delightful-fast-reliable-agentic-experiences/), [Quickstart](https://a2ui.org/introduction/how-to-use/), [SDKs](https://a2ui.org/concepts/sdks/), [Catalogs](https://a2ui.org/concepts/components/), [Overview](https://a2ui.org/concepts/overview/). Verify package names, versions and licenses before installation.

Fixed React: navigation, search, skill launcher, result cards/table, canonical detail, run status/budget, settings, review/export and sensitive confirmations. Optional generated surface: contextual draft form, comparison, evidence explanation, scoped chart/summary and follow-up questions. Stable screens never need regeneration; selection/rendering does not start inference. Static or text fallback always available.

## 2. Integration boundary

Backend receives validated scoped context and explicit provider/budget, uses allowlisted catalog and generated model instructions, parses and validates protocol/catalog plus semantic constraints, and sends a presentation surface over a separate typed API/stream. React renderer maps to VSPH components/tokens. Typed client actions map to application services; server revalidates scope, policy, confirmation, stale state and idempotency. Durable run SSE is separate and authoritative.

Initial candidate components: ResearchPlan, LeadComparison, EvidenceSummary, OpportunityChart, ContactSummary and safe Text/Form/Choice. Reference trusted DTOs, not generated scores, evidence or contacts. Aggregation and stored data lookup deterministic. Mutations route to conventional preview/confirmation; no execution on rendering or replay. Version catalog/protocol, cap message size/depth/surface count/update rate/repair attempts, discard stale/invalid surfaces. No arbitrary code, HTML, remote resources or generated permissions. Assistant off must not disable ordinary workflow.

## 3. Feasibility

Use a small synthetic comparison and plan form with mocked responses, React renderer and Python SDK. Verify negotiated version, catalog validation, safe action dispatch, fallback and transport lifecycle. Only with approved credentials/resources evaluate selected OpenAI/Ollama models against same corpus; no mandatory Gemini or silent fallback. Record valid-output and reference accuracy, latency, token/cost, peak RAM, recovery, bundle overhead and model limitations. Test malformed, unsupported, oversized and malicious components/actions, stale state, stream reconnect and duplicates. Compare static control flow.

Gate: deterministic core unaffected; invalid messages unable to mutate or grant access; accurate canonical refs; accessibility and reliable fallback; measured resource/reliability acceptable before enabling. Versions, package integration, thresholds, model capability and retention remain open. If infeasible defer A2UI without changing product direction.

The optional [TCT-004](tickets/TCT-004-a2ui-feasibility.md) records the isolated feasibility outcome; [TCT-023](tickets/TCT-023-a2ui-surface.md) is gated by affirmative feasibility and assistant integration. Neither blocks the core MVP.
