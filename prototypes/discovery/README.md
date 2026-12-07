# Discovery-first fixture prototype — TCT-002

This isolated M0 interaction experiment uses fictional businesses only. No production scaffold, external assets, provider, live source, network request, A2UI or backend. No runtime packages. Open index.html in a modern browser.

## Run on Windows

From the isolated checkout:

```powershell
Set-Location prototypes/discovery
Start-Process (Resolve-Path index.html).Path
```

Alternatively use a loopback-only static server from this directory:

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Open http://127.0.0.1:8765/ and stop the server with Ctrl+C. No build/install is required.

## Browser checks

In an isolated Python environment (Python 3.13.5 and Playwright 1.57.0 used for verification):

```powershell
python -m pip install playwright==1.57.0
python -m playwright install chromium
python test_browser.py
```

For an existing Chromium, set CHROMIUM_PATH to its executable instead of downloading a browser. Executed in isolated Linux with Chromium 144.0.7559.96:

```sh
CHROMIUM_PATH=/usr/bin/chromium python test_browser.py
```

PASS — overview, stored search, filters, sorting, keyboard/focus, all detail tabs, compare/save, empty, draft/cancel, partial/blocked/complete/cancelled playback, assistant off/on, 390px viewport, no page errors or external HTTP requests. One end-to-end assertion-based scenario, not a count of independent tests. Browser file navigation was blocked by environment policy; the test loads exact HTML using page.set_content instead. Normal file launch and loopback server launch are NOT RUN in that environment. Generated screenshots: overview.png, discover.png, evidence.png, compare.png, plan.png, mobile.png (ignored by Git). Desktop evidence and narrow detail were visually inspected; not an accessibility certification.

Verified Git blobs: index.html 1f9afcb9cf4ac93dd59fc80c6e3c5c5619aa98f1; test_browser.py 4e2fb91afbca3e20191f336830184d9d84d6e094.

### Windows reproduction — 2026-12-07

Owner @ThunderKhan reported PASS on implementation `7467dc8e7fd48569726e0af772f2c1861c3b628e` from the isolated Windows worktree using Python 3.12, Playwright 1.57.0 and Chromium 143.0.7499.4. Command: `python test_browser.py`. The full scripted journey passed, including zero page errors and external HTTP requests. The owner also reported independent review complete and directed proceeding to PR opening. Local HTML launch command ran without a reported shell error; screen-reader/comprehensive accessibility checks remain NOT RUN.

## Review journey

1. Overview: distinct stored companies, evidence records, potential opportunities, pending review, run activity and actionable evidence gaps.
2. Discover: search stored intelligence (no inference); filter sector/region and sort. Select a company, switch Overview/Audit/Evidence/Contacts/History, save independently of review, then return to results. Select multiple companies for comparison, including unknown/blocked evidence.
3. Select a research skill; change skill-specific scope and target, candidate cap and replay scenario. Close the draft without execution, or explicitly start a simulation. Advance one manually controlled fixture event or cancel. The partial/complete event is illustrative, not a new target-matched record. Unknown and blocked remain different from broken. Prior records are retained.
4. Toggle the optional assistant, ask for a deterministic evidence explanation, close it. Repeat core flow with it off (default).
5. Try an unmatched search, clear filters and repeat at a narrow viewport.

## Design rationale and provisional production decisions

Operator task: triage service fit using source evidence, not sell or chat. Domain concepts: identity resolution, audit observations, provenance, qualification, coverage, review, evidence gaps. The signature is an evidence-first adjacent canvas with separated health, priority, confidence, review and contact semantics. Brand colors from DESIGN.md: navy for identity and primary actions, core blue for active/focus, light blue for evidence accents, grey for work surface and white for content. Inter if installed, Arial otherwise; no remote fonts. Borders-only depth, 4/8px rhythm, 16px panel padding, 24px desktop page padding. Avoid a map, decorative charts and mandatory chat.

Proposed IA: Overview and Discover as primary pages; company details and comparison as contextual states of Discover. Future routes could be /overview, /discover and stable company IDs for deep links; collections, campaigns, runs, knowledge and settings remain future surfaces. Current prototype uses in-page navigation and session memory only. Desktop adjacent panels; at <=780px, stacked layout hides results while detail/compare is active. Back restores the selected result focus and retained search/filter state; exact scroll position is not persisted. Native buttons, selects, labels, dialog, skip link, focus rings, semantic headings and status announcements. Detail sections use native pressed buttons rather than custom ARIA tab widgets.

Trade-offs: standalone HTML/CSS/JS instead of React/Vite because this is a throwaway feasibility fixture, no existing production code or shared manifest. A single file makes inspection and offline launch easy; do not adopt as production architecture. Four research skills are demonstrated; deep investigation is explicitly unavailable, comparison is a stored action. Shared production routing, scoring, provider selection, persistence, real preflight, review mutations/export, pagination, stale/reconnect/error recovery, full keyboard and screen-reader audit, and production component architecture remain unimplemented. Simulated cap and scope are illustrative, not runtime policy. No claim of real research or approved business rules.

Owner-reported independent review is complete. Exact production route choices, responsive density, score presentation, and mobile filter placement remain provisional. TCT-003 should reuse validated interaction patterns, not copy this implementation or bypass M0 gating. Optional A2UI belongs to TCT-004.
