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
| `src/vsph_leads/agent_runtime/router.py` | 7 | `/experiment/agent` page + API |
| `src/vsph_leads/agent_runtime/evaluate.py` | 7 | Precision/recall scoring for fixtures |

## Run locally

1. Start SearXNG: `docker start vsph-searxng` (or run the container with `searxng/settings.yml`).
2. Start the app: `uv run vsph-leads --db <path> serve` or existing dev server.
3. Open `http://127.0.0.1:8765/experiment/agent`, pick a provider and tool protocol, run a query.

Provider keys are read from repo-root `.env` at request time; never commit them.

## Verified

- Phase 0 matrix in `PHASE0.md`.
- Live smoke (Gemini native, 2026-12-17): 5 evidence-backed leads for "dental clinics in mumbai",
  2 steps, 1 search, ~3.9s (`phase7-smoke-gemini.json`).
- Deterministic tests: `tests/test_agent_runtime.py`, `test_agent_tools.py`, `test_agent_providers.py`,
  `test_agent_flow.py`, `test_agent_experiment.py`.
- Known limits: Groq free-tier daily token cap (429) throttles repeated runs; OpenRouter key is a
  placeholder; Kilo has no credits; Gemini 3 native tools require `thoughtSignature` round-trip
  (handled) and reject JSON-schema keywords like `additionalProperties` (stripped).

## Next

- Run the same query across providers/modes and record precision/recall with `evaluate.py`.
- Compare against the old `/experiment` flow (on `tct/TCT-R-EXPERIMENT-live-leads-discovery`) after
  merging or cherry-picking the comparison UI.
