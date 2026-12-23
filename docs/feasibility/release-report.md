# Local lead-generation handoff — TCT-025

**Date:** 2026-12-23 · **Branch:** `feat/local-product-completion` on ThunderKhan/vsph-leads
**Disposition:** Ready for local handoff and user acceptance on the tested branch; **not** a production deployment or claim of live-provider availability.

## Scope and integration

This branch combines the fork's main (`d6ce664`), Hardik's live discovery integration (`a8cb740`) and product completion/polish branch (`3a440d8`). It preserves existing data and migrations. The product scope is discovering, inspecting, saving, comparing and exporting leads on a user's own computer, not campaign management. Campaign navigation and launch affordances have been removed from the main UI; historical data and backend contracts remain intact. No background campaign worker is required to find real leads.

- Discover now has a clear live-search entry, source-backed business details, optional research-readiness ordering by available observed details (not a sales score), selection, local saves, stored search and side-by-side comparison.
- Settings contains model selection and BYOK credentials; explicit searches use the selected provider only. Supported adapters are described in README. The existing local provider and source service need to be available. No external call is made merely by browsing or starting the workspace.
- Model outputs are validated against public source evidence. Unsupported fields are omitted, and optional communication/contact fields cannot borrow evidence from unrelated businesses; shared listings are treated conservatively. This is not independent verification of ownership or contactability.
- Homepage checks are explicit, bounded HTTP/HTTPS observations for a saved candidate website. They report status and static HTML metadata, not rendered accessibility, a guarantee of website quality, or an opportunity score.
- Native CSV and actual .xlsx export support selected/displayed live and stored results, with explicit public-contact inclusion, source links, safe spreadsheet values, and no outreach. A saved reviewed-opportunity export retains its displayed review snapshot. The existing recorded ranking/assessment tools are labeled as recorded/sample evidence, not live sales predictions.
- The obsolete standalone discovery experiment is retired in favor of the Discover workflow. No keys, fixtures masquerading as real companies, private databases, or local build artifacts are published.
- The local assistant provides evidence-backed stored summaries, comparison and explicit research draft handoff; it does not silently make provider calls. Knowledge save/apply is one local action. A2UI remains optional and not required for the core flow.

## Verification evidence

Tested on Linux, Python 3.12, the locked frontend and Python dependencies, Chromium. No live public-search or model-provider requests made; browser acceptance used actual compiled UI + real ASGI routes + deterministic external adapter fixtures.

- Fresh temporary SQLite initialization and `npm run dev`: Vite and backend both healthy, empty real workspace and provider-not-configured state, both child processes cleaned up.
- TypeScript and Vite production build passed. Bundle-size warning is nonblocking for the local app.
- Broad offline regression before the final quality pass: 473 passed, one platform-dependent skip, including the one loopback test rerun successfully without the environment's SOCKS proxy. Focused final regressions followed the changed paths.
- End-to-end compiled-browser acceptance: BYOK through Settings → live runtime fixture → sourced lead and unsupported lead/field rejection → CSV and real OpenXML .xlsx downloaded and parsed → explicit local save → persisted source field provenance → rate-limit retains prior results → explicit homepage check. No outbound browser traffic.
- Final quality pass: 28 responsive rendered states (320, 390, 768, 1440 CSS px), keyboard/focus, labels, no horizontal overflow, no accidental external browser requests; 10 Discover/search/compare/recorded browser tests; final mobile assistant, company dossier, Overview and Knowledge flows pass.
- Export quality: 24 backend + six client tests; independent spreadsheet reader opened both generators' workbooks, preserved cell types, line breaks, literal null marker and safe formula text; freeze/filter and widths checked. Reviewed opportunity Chromium download pass.
- Provider/runtime quality: 87 targeted passes and one Windows-only skip on intermediate pass; 53 final provider/runtime/live/experiment tests pass. Removed repeat tool-schema generation and incidental evidence DB writes, corrected complete tool-response contracts, sanitized errors and resource closure. No live test/provider spends.
- Public lookup, source-evidence association, homepage and flow: 55 final tests pass (including real offline browser redirect/subresource behavior, private-address denial, failed-page evidence rejection, unrelated contact rejection and shared listing ambiguity).
- Repo-local Impeccable Distill/Polish/Adapt, Charles/Unslop, interface and WCAG guidance applied manually to actual rendered pages; local web-quality HTML audit reported zero issues/warnings. Python architecture, resource-management, performance, security, differential review, test and verification skills applied to changed backend boundaries. No claim that an unavailable design CLI was executed.

## Remaining acceptance and limitations

1. Run README commands on Windows, including the local SearXNG JSON service, and choose a model/provider with the user's own API key (or Ollama). Try one permitted real search. Rate limits, provider model capability, SearXNG network availability, public-site accessibility and operating costs depend on the user's environment. No Windows or live-provider/account/credit verification performed here.
2. Real leads can be fewer than requested because evidence may be unavailable or ambiguous. Saved business identities and websites are candidate records, not identity/ownership verification. Readiness ordering counts sourced data availability. This local app is not a geographic mapping service and does not invent coordinates.
3. Ordinary usage has no shared account, admin approvals, attestations or extra confirmation dialogs; keys are server-side and the app remains bound to loopback with basic same-origin/CSRF and validated public network destinations. Do not expose the no-login workspace publicly. No official production security sign-off implied.
4. Human maintainer checks and accepts this feature branch before any merge. No upstream/main refs altered and no deployment, prospect contact, or paid provider requests. Rollback is switching back to the prior branch; no schema changes in this slice, and the separate local SQLite workspace should be preserved/backed up.

See README for exact setup, launch and verification commands. The published branch tree is compared against the tested local Git tree; use the actual feature-branch HEAD in the final handoff.

### BDE usability follow-up

After the local user review, default Settings now shows plain-language status and next actions; technical health details only appear on request. Sidebar starts collapsed on every full page load, with manual desktop expansion and independent mobile navigation. Normal model setup is entirely in the app: choose provider, paste and save a key, choose and save a model. Remember-on-device is offered by secure storage where supported; otherwise the key is session-only. Existing developer environment configurations remain compatible without exposing an environment option to normal users. Provider setup changes refresh the health summary. The saved-business screen shows the observed location and linked public sources rather than raw URLs or empty fields; Overview, Knowledge and assistant labels are simplified.

Focused verification: 19 operations API/service tests, production TypeScript/Vite build, three Settings/Overview browser cases, two provider + full live discovery/save/export browser cases, two saved-dossier/Knowledge browser cases, and two responsive/assistant browser cases passed. These are offline checks; no actual external provider request or Windows credential-vault check was performed.

### Supplied UI components follow-up

The exact public MIT affectUI ShimmerLoader and ThinkingLoader source modules are vendored with their upstream license and verified blob hashes in `frontend/src/ui/vendor/affectui`. Stored and ranked loading placeholders use the supplied Skeleton; live lead search and the local assistant show the supplied ThinkingLoader only for real pending requests, each with one truthful controlled label. The original component's illustrative default phase cycle is not used.

For notifications, the user approved a separately authored, dependency-free implementation: actual confirmed lead saves, key/model mutations and prepared exports trigger short dismissible messages. Errors remain actionable inline; no autoplay sound, secret persistence, simulated progress or proprietary Kobra source was added. The Kobra toast's public-source redistribution restriction prevents vendoring it in this public fork. Public MIT beUI AgentProgress and AI Sidebar were not added because the existing pending indicator and fixed workspace navigation do not benefit from a duplicate progress widget or a mutable project/resource tree with unrelated dependencies.

Production build, focused real local provider/notification, assistant, complete live lead save/export, and delayed loader/skeleton browser tests passed. Under the existing CSP, the exact CSS template bodies are supplied in an external stylesheet adapter so the original TSX remains unchanged; reduced motion and the actual pending state were verified. The dependency list and database schema are unchanged.

### Microinteraction consistency

The final CSS-only polish keeps the existing functional interactions: 240ms desktop sidebar, 160ms mobile menu chevron and 150ms disclosure; 220ms/180ms assistant drawer; 220ms/200ms result dossier with matching retained-content timing; quieter button/checkbox press feedback, 120–150ms control transitions, and 150ms status/notification changes. Existing model/key/save/export actions, keyboard focus restoration, and source evidence remain unchanged. Movement is disabled or reduced for reduced-motion preferences; new hover effects are gated to hover-capable inputs. No new dependencies, backend changes, fake progress, or proprietary source. Production build, matrix timing/reduced-motion and delayed live-save checks, Settings keyboard/transition check, and 28-state responsive/full compiled release verification passed.

### Unified Discover follow-up

The user confirmed that a separate live-discovery panel created an unnecessary step. The normal Discover screen now starts with Web search and its primary query input and Find leads action. Saved businesses is an explicit scope in the same screen; it loads and searches local records without calling the model or public search backend. Switching scopes, seed suggestions or entering Settings never silently starts web research; the live query and previous result are retained in memory when returning from provider settings. Preview and existing stored-business links remain read-only/stored as appropriate. Secondary recorded research still works separately. A valid query submitted before setup provides a direct, actionable provider/model/key message, not a silent disabled interaction. Provider readiness does not claim the local SearXNG service is running; a failed web-search request gives the specific local search-service/JSON endpoint instruction and retains previous results.

The production build passed; owned direct Discover, recorded/preview, and broad stored-browser regressions passed across final build runs. Provider, saved comparison, campaign-removal, and 32-state responsive browser checks passed. No backend, key persistence, dependency, database or external-provider behavior changed; the first real Windows search still requires a reachable local SearXNG JSON service and working provider account.
