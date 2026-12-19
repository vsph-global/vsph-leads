# Agent runtime experiment (Phase 0–7)

Provider-independent tool loop: the model plans and proposes tool calls; the runtime owns
permissions, tool execution, budgets, evidence and validation. Built alongside `/experiment`
on branch `experiment/agent-runtime` (worktree `vsph-leads-agentflow`).

## Layout

| Path | Phase | Purpose |
| --- | --- | --- |
| `prototypes/agent-runtime/` | 0 | Capability probe, SearXNG settings, baseline capture |
| `src/vsph_leads/agent_runtime/contracts.py` | 1 | Model/tool/evidence/run contracts |
| `src/vsph_leads/agent_runtime/runtime.py` | 1 | Bounded loop, tool validation, evidence store |
| `src/vsph_leads/agent_runtime/search.py` | 2 | `search_public` tool + SearXNG adapter |
| `src/vsph_leads/agent_runtime/fetch.py` | 3 | `fetch_page` / `extract_page`, SSRF guard |
| `src/vsph_leads/agent_runtime/browser.py` | 4 | `browser_open` Playwright headless tool |
| `src/vsph_leads/agent_runtime/providers.py` | 5 | Groq/Gemini/NVIDIA/OpenRouter/FreeAI/Kilo adapters |
| `src/vsph_leads/agent_runtime/flow.py` | 6 | Discovery flow + evidence-backed lead validation |
| `src/vsph_leads/agent_runtime/verify.py` | 8 | Field-level verification: name, website, source URL per evidence ID |
| `src/vsph_leads/agent_runtime/router.py` | 7 | `/experiment/agent` page + API |
| `src/vsph_leads/agent_runtime/evaluate.py` | 7 | Precision/recall scoring for fixtures |

## Run locally

1. Start SearXNG: `docker start vsph-searxng` (or run the container with `searxng/settings.yml`).
2. Install dependencies and the Chromium binary used by `browser_open`: `uv sync` then `uv run playwright install chromium`.
3. Start the app: `uv run vsph-leads --db <path> serve` or existing dev server.
4. Open `http://127.0.0.1:8765/experiment/agent`, pick a provider and tool protocol, run a query.

Provider keys are read from repo-root `.env` at request time; never commit them.

## Verified

- Phase 0 matrix in `PHASE0.md`.
- Field-level verification (`verify.py`): every kept lead cites a tool-returned `source_url`;
  `name` must appear in that source's evidence text, and `website` must match the source domain,
  appear in the source evidence/links, or match another tool-returned evidence URL. Each verified
  field carries supporting evidence IDs (`field_evidence`); unsupported core fields reject the lead.
- Rich lead details like `/experiment`: `location`, `phone`, `email`, `person`, `role`, `linkedin`,
  `instagram`, `size`. Optional fields are kept only when found in tool evidence (otherwise nulled
  and omitted from `field_evidence`). The flow prompt asks the model to fetch/extract at least three
  result pages and call `browser_open` on at least one result URL, so contacts and people come from
  page text, not just search snippets.
- Browser usage (2026-12-18): the flow prompt requires `browser_open` on at least one result URL;
  Gemini native called it and stored page evidence in both direct and `/experiment/agent` runs
  (`phase8-smoke-gemini-browser.json`; UI run: 4 leads, 0 rejected, browser evidence present).
  The API route runs discovery in a worker thread because Playwright's sync API cannot run inside
  the FastAPI event loop. If a page blocks or times out, the tool returns an error and the model
  can continue with the remaining evidence.
- Live smoke (2026-12-17):
  - Gemini native: completed, 4–5 evidence-backed leads for "dental clinics in mumbai", 2 steps,
    1 search, ~4–9s (`phase7-smoke-gemini-native.json`).
  - Gemini JSON fallback: `MALFORMED_FUNCTION_CALL` from the model; runtime reports
    `provider_error` instead of fabricating leads.
  - NVIDIA native (2026-12-18): completed, 5 evidence-backed leads after raising the NVIDIA output
    budget to 8192 tokens. Root cause: `finish_reason=length` at 2048 tokens, with reasoning tokens
    consuming most of the budget and truncating the final JSON. Recorded in
    `phase8-smoke-nvidia-native.json`; the older failure is in `phase7-smoke-nvidia-native.json`.
- FreeAI native (2026-12-18): completed, 3 evidence-backed leads after raising the output budget to
  8192 tokens (and timeout to 240s). Root cause: `finish_reason=length` at 2048 tokens; reasoning
  tokens consumed most of the budget and truncated the final JSON. FreeAI's `auto/chat:free` routed
  to `nemotron-3.5-lightning-free`; a full run is slow (~4 min). Recorded in
  `phase8-smoke-freeai-native.json`. One earlier 8192-token attempt hit the old 12-step budget while
  still exploring pages.
- Lead range (2026-12-18): prompt asks for five to fifteen evidence-backed businesses, `search_public`
  defaults to 15 results, and `verify_leads` hard-caps verified leads at 15. Discovery limits are
  32 steps / 40 tool calls. The five-lead minimum is a prompt target only: if fewer than five
  businesses have tool evidence, the run returns fewer instead of inventing or padding leads.
  Earlier ten-lead live Gemini run: completed, 8 evidence-backed leads, 0 rejected, 10 steps,
  9 tools, ~55s (`phase9-smoke-gemini-10.json`). Live 5–15 run: completed, 8 evidence-backed
  leads, 0 rejected, 9 steps, 8 tools, ~41s (`phase9-smoke-gemini-5-15.json`).
- Structured discovery prompt (2026-12-18): replaced the flat system prompt with sections
  (goal, workflow, field rules, output), an explicit stop condition, anti-duplicate/anti-repeat
  rules, and a fallback from `fetch_page` to `browser_open`. OpenRouter native live run on the
  same query: completed, 5 evidence-backed leads (old prompt: 4), 0 rejected, 12 steps / 11 tools
  (old: 10 / 9), ~108s (old: ~87s), browser evidence present
  (`phase10-smoke-openrouter-structured.json`). Gemini live retries after the prompt change hit
  transient upstream HTTP 503 high-demand errors, so its post-change live run is unverified.
- OpenRouter native (2026-12-18): completed, 4 evidence-backed leads, 10 steps, 9 tools, ~100s,
  with browser evidence (`phase8-smoke-openrouter-native.json`). Two causes: the worktree `.env`
  still held the placeholder key, and `z-ai/glm-5.3:free` returned an upstream 429 from OpenRouter's
  shared free pool. Switched to `nvidia/nemotron-3.5-lightning:free` with an 8192-token budget;
  placeholder keys now fail with a clear message instead of an HTTP 401.
- Deterministic tests: `tests/test_agent_runtime.py`, `test_agent_tools.py`, `test_agent_providers.py`,
  `test_agent_flow.py`, `test_agent_experiment.py`.
- Known limits: Groq free-tier daily token cap (429) throttles repeated runs; Kilo has no credits;
  OpenRouter free models share upstream rate limits (daily free request cap applies); FreeAI is slow
  (~4 min per full run); Gemini 3 native tools require `thoughtSignature` round-trip (handled) and
  reject JSON-schema keywords like `additionalProperties` (stripped). NVIDIA is slower (~75s) and
  its reasoning tokens consume the output budget, hence the larger provider limit.

## Next

- Run the same query across providers/modes and record precision/recall with `evaluate.py`.
- Compare against the old `/experiment` flow (on `tct/TCT-R-EXPERIMENT-live-leads-discovery`) after
  merging or cherry-picking the comparison UI.
