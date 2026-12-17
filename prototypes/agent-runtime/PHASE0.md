# Phase 0 — Capability spike report

Date: 2026-12-17 · Branch: `experiment/agent-runtime` · Worktree: `vsph-leads-agentflow`

## SearXNG
- Local container `vsph-searxng` (`searxng/searxng:latest`) on `http://127.0.0.1:8888`.
- JSON API enabled via `searxng/settings.yml` (`search.formats: [html, json]`, limiter off).
- Probe query `dental clinics in mumbai` returned 20 results with URLs/snippets.
- Restart command:
  `docker start vsph-searxng` (or `docker run` with the settings volume from `searxng/settings.yml`).

## Playwright headless
- Chromium launch + navigation to `https://www.dazzle.dental/` succeeded (title returned).
- No login, no form submission, one page.

## Tool-calling capability matrix (`phase0_probe.py`)

| Provider | Model | Native tool call | JSON action fallback | Notes |
| --- | --- | --- | --- | --- |
| Groq | `openai/gpt-oss-20b` | PASS (1.0s) | PASS (0.5s) | `phase0-groq.json`; later run hit daily TPD 429 (200k tokens/day limit) |
| Gemini | `gemini-3.5-flash-lite` | PASS (0.7s) | PASS (0.8s) | |
| NVIDIA NIM | `nvidia/nemotron-3.5-super-vl-120b-a12b` | PASS (1.8s) | PASS (2.7s) | model auto-picked from `/v1/models` |
| FreeAI | `auto/chat:free` | PASS (3–8s) | PASS (3–4s) | slow but valid |
| OpenRouter | `z-ai/glm-5.3:free` | BLOCKED | BLOCKED | `OPEN_ROUTER_API_KEY` is a placeholder (`your...`); needs real key |
| Kilo | `kilo-code` | BLOCKED | BLOCKED | HTTP 402, account has 0 credits |

Raw results: `phase0-results.json`, `phase0-groq.json`.

## Baseline: current `/experiment` Groq result
- `POST /experiment/api/search` with `dental clinics in mumbai` returned 5 candidates (saved in `phase0-baseline-groq.json`):
  World Dental Specialities, OPUS Dental Specialities, Roots Dental Clinic, Dazzle Dental Clinic, Fort Dental Clinic.

## Gate outcome
- **PASS:** SearXNG + Playwright + native tool calling proven on Groq/Gemini/NVIDIA/FreeAI.
- **Follow-ups:** Groq free-tier daily token limit will throttle demo runs; OpenRouter needs a real key; Kilo needs credits/free model.
- Fallback protocol verified: JSON action object is emitted and parseable by all working providers.
- Proceed to Phase 1 (contracts + runtime skeleton with fake provider).
