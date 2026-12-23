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

Open **http://127.0.0.1:8765**.

The default database is `~/.vsph-leads/workspace.sqlite3` (under your Windows user folder). Initialization applies schema migrations without replacing existing records. To use a separate workspace, set `VSPH_LEADS_DB` in your shell before initialization and startup. Visit **/preview** to explore a populated fictional workspace: Overview, Discover (Web search and Saved businesses), business evidence and review, Knowledge, Settings, and an example Ask AI conversation. Preview navigation stays in the sample workspace; real search, credentials, saving, and other data-changing actions are disabled. No API calls are needed by the sample, and its document policy blocks network connections. Use **Exit preview** to return to the real workspace. A fresh real workspace starts empty; example records are not live leads.

## Live lead generation (bring your own key)

Live discovery uses the agent runtime to search public sources and return grounded business results. **Discover** opens directly to **Web search**. Enter a business type and location, choose a lead target (25 by default, up to 50), and select **Find leads**. This is a target, not a guaranteed count: the bounded research run may return fewer businesses that can actually be verified. When fewer are returned, expand **Why fewer leads?** for observed model proposals, source verification and search counts. Missing website/contact details do not disqualify independently supported businesses. While a search is running, select **Cancel search** to stop further model and research calls after the current call finishes or times out. The app shows when cancellation has actually completed and preserves previous results. Use the compact result filters to require available website, phone, email or LinkedIn details; changing these filters does not run another web search. Switch to **Saved businesses** in the same screen to view or search local records without contacting a provider.

### 1. Start a local search service

Live discovery needs a SearXNG instance with JSON results enabled. An existing instance is fine; set `SEARXNG_URL` to its address (default `http://127.0.0.1:8888`). If you have Docker Desktop, the repository includes a local-development SearXNG configuration:

```powershell
docker run -d --name vsph-searxng -p 127.0.0.1:8888:8080 --mount "type=bind,source=$((Get-Location).Path)/prototypes/agent-runtime/searxng/settings.yml,target=/etc/searxng/settings.yml,readonly" searxng/searxng:latest
```

On later sessions, run `docker start vsph-searxng` instead of creating another container. The sample configuration enables JSON search for loopback use; it is not a hardened public deployment. Search-engine connectivity and rate limits can vary.

### 2. Choose your own provider and model

Open **Model provider settings** from Live discovery or workspace settings. Choose your provider, paste your API key, and select **Save API key**. Then enter a model ID or select **Discover models**, choose the model, and select **Save model**. All normal setup happens in the application; no configuration files are needed. You can save keys for different providers and explicitly switch between saved providers in Settings. The app retains each provider’s chosen model and tool-calling mode. Switching does not call a provider or fall back to another account; a session-only key must be entered again after the app restarts.

Supported providers: Groq, Google Gemini, OpenAI, NVIDIA, OpenRouter, FreeAI, Kilo Gateway and local Ollama. Ollama requires no API key; run it at `http://127.0.0.1:11434`, select **Connect Ollama** and choose an installed model.

On supported Windows devices, **Remember key on this device** is selected by default and keeps the key in secure device storage. Uncheck it if you prefer a session-only key. On other systems, the key stays only in server memory for the current session and must be entered again after restarting. A saved key is never returned to the browser. The optional connection test makes one small model request; use **Advanced** to change tool calling for models that require JSON actions instead of native function calls.

Cloud providers can incur charges; supported models and limits depend on your account. No provider requests are made merely by starting the application or browsing stored leads. Explicit search/connection operations use the configured account without automatically switching providers. Provider failures distinguish invalid keys, access, model or request problems, rate limits, timeouts and temporary service issues from a local SearXNG search-service failure. No external error body or credential is displayed.

### 3. Find, review and export leads

1. Enter a business search such as "dental clinics in Gorakhpur" and select Find leads.
2. Inspect the returned businesses and source links. Result cards show the number of distinct sources. Open **Source evidence** on the selected result to see bounded excerpts from search snippets or fetched public pages, observation dates and the fields supported by those excerpts. Excerpts are available for the current live result; saving retains verified business details and source links, not the excerpt text. Missing or unsupported contact details are not invented; a live run may return no results or fewer than requested.
3. Save selected businesses to the local workspace. Existing stored results stay separate from preview and recorded examples.
4. Inspect and review the stored businesses and available assessments; download displayed results as CSV or Excel (.xlsx). Public business contact values are available where supported by evidence, not guessed. Assessment snapshot exports represent the displayed assessments, not a current review decision.

Live discovery sends your search terms to the search service and relevant public source evidence to the selected model provider. Keep sensitive company information out of external searches and use an account you are authorized to use. Keep the server and SearXNG bound to loopback; do not expose this no-login workspace via tunnels, reverse proxies, or public hosting. The tool does not contact prospects.

## Checks and development

Existing developer environment-based credentials remain supported for compatibility, but normal users should save keys inside the application. Never commit credentials.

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
