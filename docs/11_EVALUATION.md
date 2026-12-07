# Evaluation, Benchmarking and Quality Specification

**Version:** 0.3 | **Status:** Draft evaluation protocol, no benchmark results | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [MVP](02_MVP.md) · [Harness](09_HARNESS.md)

## 1. Evaluation question

Does bounded agentic research produce more useful, evidence-backed website opportunities than deterministic discovery and auditing at acceptable cost, latency and resource usage? The existence of a harness is not a success metric. If deterministic logic performs as well or better, reduce model use. Test model quality separately from source quality, extraction and scoring.

## 2. Baselines and experiments

B0: manually supplied or approved-source candidates, deterministic screening/audit, rule-based qualification and public contact extraction. B1: same candidate set and audit evidence, one structured model assessment without tool loop. A1: same inputs and tools, bounded adaptive research loop. Optional later: alternate prompt/model/strategy variants, but no automatic self-modification.

Use paired runs with frozen data snapshots, same source/candidate constraints and budgets where meaningful. Report additional live search yield separately. Record configuration, prompt/rule versions, model IDs, tool versions, OS/hardware, seed where supported and execution environment. Model outputs can vary; repeat a subset and report variation. Replaying stored tool observations tests runtime logic, not fresh web coverage.

## 3. Test corpus and labeling

Synthetic local fixtures: healthy site, obsolete-looking but functional site, mobile overflow, broken link, missing contact path, no discovered domain, ambiguous duplicate, rate-limited/blocked site, JS-only public page, conflicting source, prompt injection, private network redirect. Mock model outputs: valid, malformed, unknown tool, fabricated evidence, repeated call, provider errors, timeout and cancellation. No live credentials or real prospect PII in public test fixtures.

Pilot review set (proposed): 30–50 diverse candidate businesses across selected sectors/regions, including likely good and poor fits. This is an evaluation sample target, not a production quota. Use reviewer rubric: identity correctness, observed issue correctness/materiality, service fit, evidence support, uncertainty labeling and contact relevance. Labels relevant/not relevant/inconclusive with reason. Multiple reviewers when possible; record disagreements and adjudicate. Split by company/domain into development and held-out evaluation to avoid leakage; do not tune on held-out results.

## 4. Metrics

| Metric | Definition |
| --- | --- |
| Identity precision | Correctly resolved reviewed identities / reviewed resolved identities |
| Lead precision | Human-confirmed relevant research-qualified / reviewed research-qualified |
| Recall on labeled set | Relevant candidates qualified / all labeled relevant candidates |
| Evidence accuracy | Supported factual claims / reviewed factual claims |
| Evidence coverage | Claims requiring evidence with valid references / such claims |
| Audit precision/recall | Per-check true positives and misses on labeled fixture/sample |
| Duplicate rate | Unintended duplicate identities / candidate output records |
| Contact relevance | Relevant sourced business contacts / reviewed returned contacts |
| Unknown handling | Correct unknown/blocked/inconclusive states / cases requiring them |
| Yield | Qualified unique leads / investigated unique candidates |
| Resource efficiency | Model calls, tokens, estimated cost, elapsed time and peak RAM per run and qualified lead |
| Recovery | Interrupted cases correctly resumed or terminated without duplicate local results |
| Review effort | Median time and corrections needed to verify opportunity |

Publish numerators, denominators, sample size, missing-label counts and uncertainty. If denominator is zero, metric is undefined, not 100%. Include rejected, partial and failed runs; report estimated vs confirmed API usage separately. Lead approval is not a sales conversion probability. Recall cannot be measured over the entire open web; restrict it to labeled sets.

## 5. Proposed quality gates

Hard invariants: zero known secret exposures, unauthorized network requests, fabricated evidence accepted by validator, unbounded loops or duplicate local effects in controlled tests; every completed research-qualified lead passes all eligibility gates. Every terminal run reports accurate status and stop reason. Unit/integration/regression fixtures deterministic. These are acceptance expectations, not results.

Experimental pilot targets for discussion: >=80% lead precision and >=95% reviewed evidence accuracy, 100% evidence references for qualifying claims, >=90% correct unknown handling in labeled test cases. Do not claim statistical confidence from small samples or approve targets without business owner agreement. Throughput, budget, RAM and latency thresholds remain open until feasibility measurements. Compare A1 against B0/B1, including confidence and marginal improvement per cost; do not add autonomy simply for complexity.

## 6. Failure matrix and reporting

Test interruption before model/tool dispatch, ambiguous network return, after artifact write, after DB commit, stale worker lease, cancellation mid-browser, quota reached, SSE reconnect, corrupt/missing artifact, database lock, provider unavailable, invalid key, missing model, unsupported output, malicious retrieved text, CSV injection and restore. Validate no unauthorized fallback or policy escalation.

Report: objective, sample/labels, configuration, baseline/agent comparison, per-source results, confusion matrix and false positive examples, evidence quality, contact quality, cost/runtime/memory, failure cases, limitations and recommended decisions. Separate defects in data source, identity, audit, model, validator, qualification and UI. Store public synthetic reports only; operational data local. No implementation or release timeline is set here.

## 7. Discovery UX and generative UI evaluation (v0.3)

Use synthetic API/event fixtures and identical stored data across deterministic and assistant-enabled flows. Test search/filter/page correctness, no inference on stored reads, explicit start/budget, selection/focus/scroll retention, save/compare/review/export, partial events, reconnect, cancellation and stale data. Measure successful operator tasks and time to evidence review. Check keyboard/screen reader manually and responsive behavior.

A2UI feasibility: compare static plan/comparison against generated surface. Record protocol/catalog/SDK/model, schema and semantic validity, rejected actions, evidence-reference accuracy, first useful render latency, tokens/cost, peak RAM, fallback and bundle overhead. Test unknown components, malformed/oversized messages, invalid/cross-company IDs, injection, out-of-order/replayed updates, dropped stream and provider failure. No numerical threshold or passing result assumed; core workflow works with A2UI disabled. See [generative UI](17_GENERATIVE_UI.md).
