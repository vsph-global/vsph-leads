# VSPH Lead Intelligence

A local-first lead-generation workspace for finding businesses, investigating public evidence, reviewing opportunities and exporting useful results. The application stores workspace data locally in SQLite. No account, administrator, deployed backend or shared API key is required.

## Run locally

Prerequisites: Python 3.12 or 3.13, [uv](https://docs.astral.sh/uv/), Node.js 22 or newer, and npm. From the project root in PowerShell:

```powershell
uv sync --frozen --extra test
npm ci --prefix frontend
uv run --frozen python -m playwright install chromium
uv run --frozen vsph-leads init
npm run dev
```

Open **http://localhost:5173**. To stop both servers, press Ctrl+C in the terminal. The backend listens on 127.0.0.1:8765. These commands also work on macOS and Linux; Linux may additionally need Chromium's system dependencies.

For a compiled, single-server local build:

```powershell
npm run build
uv run --frozen vsph-leads serve
```

Open **http://127.0.0.1:8765**. If using a root `.env` file for credentials, the development launcher reads it for the backend; the standalone server also reads provider settings from this file. Keep `.env` private.

The default database is `~/.vsph-leads/workspace.sqlite3` (under your Windows user folder). Initialization applies schema migrations without replacing existing records. To use a separate workspace, set `VSPH_LEADS_DB` in your shell before initialization and startup. Visit **/preview** to inspect clearly labeled sample data without changing your real workspace. A fresh real workspace starts empty; recorded examples are not live leads.

## Live lead generation (bring your own key)

Live discovery uses the agent runtime to search public sources and return grounded business results. Search on the **Discover** page for stored businesses, or start **Live discovery** to find new leads on the web.

### 1. Start a local search service

Live discovery needs a SearXNG instance with JSON results enabled. An existing instance is fine; set `SEARXNG_URL` to its address (default `http://127.0.0.1:8888`). If you have Docker Desktop, the repository includes a local-development SearXNG configuration:

```powershell
docker run -d --name vsph-searxng -p 127.0.0.1:8888:8080 --mount "type=bind,source=$((Get-Location).Path)/prototypes/agent-runtime/searxng/settings.yml,target=/etc/searxng/settings.yml,readonly" searxng/searxng:latest
```

On later sessions, run `docker start vsph-searxng` instead of creating another container. The sample configuration enables JSON search for loopback use; it is not a hardened public deployment. Search-engine connectivity and rate limits can vary.

### 2. Choose your own provider and model

Open **Model provider settings** from Live discovery or the workspace settings. Select a provider and credential source, save the configuration, enter and save your key if needed, then enter or select the model ID and save it. Choose native tools when your model supports function calling, or JSON actions when it does not. The connection test is optional and makes one small model request.

Supported providers and server environment variables:

| Provider | Key variable |
| --- | --- |
| Groq | `GROQ_API_KEY` |
| Google Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| NVIDIA | `NVIDIA_API_KEY` |
| OpenRouter | `OPEN_ROUTER_API_KEY` |
| FreeAI | `FREEAI_API_KEY` |
| Kilo Gateway | `KILO_API_KEY` |
| Ollama (local) | No API key; use Ollama on `http://127.0.0.1:11434` and select an installed model |

For cloud providers, choose a session-only key (kept in the server's memory until restart), Windows Credential Manager when available, or an existing root `.env`/process environment secret. To use a file, copy `.env.example` to `.env`, fill only your chosen provider's key, restart the backend, and select its environment credential source. Do not commit credentials. Cloud providers can incur charges; supported models and limits depend on your account. No provider requests are made merely by starting the application or browsing stored leads. Explicit search/connection operations use the configured account without automatically switching providers.

### 3. Find, review and export leads

1. Enter a business search such as "dental clinics in Gorakhpur" and select Find leads.
2. Inspect the returned businesses and source links. Missing or unsupported contact details are not invented; a live run may return no results or fewer than requested.
3. Save selected businesses to the local workspace. Existing stored results stay separate from preview and recorded examples.
4. Inspect and review the stored businesses and available assessments; download displayed results as CSV or Excel (.xlsx). Public business contact values are available where supported by evidence, not guessed. Assessment snapshot exports represent the displayed assessments, not a current review decision.

Live discovery sends your search terms to the search service and relevant public source evidence to the selected model provider. Keep sensitive company information out of external searches and use an account you are authorized to use. Keep the server and SearXNG bound to loopback; do not expose this no-login workspace via tunnels, reverse proxies, or public hosting. The tool does not contact prospects.

## Checks and development

```powershell
npm run build
npm run test:dev
npm run test:search --prefix frontend
npm run test:modules --prefix frontend
uv run --frozen --extra test pytest
```

The normal lead-generation workspace does not require a background worker or a scheduled campaign. Existing recorded workflows and maintenance utilities remain available for legacy data and development; no legacy queue is started automatically. Automated tests use offline fixtures or mocked provider requests; they do not validate the availability of your own provider account, credits, SearXNG or external sites.

- [START](START.md) — contributor and agent entry point
- [Documentation index](docs/01_INDEX.md)
- [STATE](STATE.md) — milestones and outstanding gates
- [TCT backlog](docs/tickets/README.md)
