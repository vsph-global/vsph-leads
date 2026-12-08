# TCT-016 Overview — integration boundary

Feature-local work, not yet wired into the production app. No shared writer slot was taken.

## Read contract

GET /api/overview returns exact workspace-wide distinct company and audit/run status counts, up to eight recent companies, eight active runs and eight terminal runs. Captured evidence counts distinct companies with a measured-fixture HTTP observation or a stored browser capture. It does not count unmeasured HTTP rows as captured evidence. Audit attempts count every persisted HTTP/browser audit, including blocked/error. Run counts are based on runs.status, not jobs, durations or event guesses. Recent activity is the maximum recorded source, seed or audit timestamp, with company ID tie-break. Run ordering is updated_at descending, ID ascending. Counts and membership share a SQLite read transaction; accepted detail reads use separate short transactions, with a separate timestamp. No qualification or contact metrics. Unknown is null for missing audit records/times.

## Serialized integration work still required

After TCT-014 releases the shared-write slot and current upstream is synchronized:

1. In app.py, import OverviewService and the feature router; construct app.state.overview using the existing engine, discovery, audit and browser_audit services, and register the router before the static mount. Use the existing Host/Origin middleware and error handling.
2. Register the Overview surface in the existing React entry point/shell. Preserve root Discover deep links (company, q, offset) and session comparison selection. A query-based view selector is compatible with the same-origin static root. Browser history must restore the intended surface.
3. Wire OverviewNavigation callbacks to existing contextual CompanyProfile and DurableRunSection. Existing profile starts on Overview and durable run selection is internal; a minimal coordinated initial-section/initial-run handoff is needed. Do not duplicate the run monitor. Validate the exact company/run relationship and preserve existing explicit mutation confirmations.
4. Execute feature-local tests and add integrated API/Host/Origin, navigation, browser, narrow layout, focus, invalid-response and security regression checks. Capture desktop and narrow screenshots and inspect them. Test the actual built app and complete the synthetic demo sequence.

This is not a complete vertical slice, not a demo-ready application, and not accepted. Feature tests, frontend build and browser verification have not run in the connector-only session.


## Isolated verification at implementation commit

The connector-only implementation commit is `2f1f6b662251dfd04bddc6ee16637969d09288a8`. Published blobs were copied into an isolated Linux scratch directory and verified with `git hash-object` before executing these limited checks:

- PASS — `tsc --strict --target ES2022 --lib ES2022,DOM --module commonjs --outDir out api.ts` (TypeScript 5.8.3, exact blob `d1cf61ac72c2da94559bcee2ffa49b071c8e8a7e`); seven Node validator cases and three count arithmetic assertions passed. Not the React production build.
- PASS — exact `service.py` and `contracts.py` blobs `767125086aebbd2eada63ec6c770feb43b639deb` and `c0a4ac13e5a27233bc5bf370c5562968c738c3cc` exercised via Python 3.13.5, SQLAlchemy 2.0.50 and Pydantic 2.13.5 on in-memory SQLite with schema-shaped tables and import doubles for unavailable accepted services. Six assertion groups passed: empty workspace, distinct company/evidence counts, all eight run statuses/stage outcomes, bounded recent company ordering, run/event projection and rejection of unknown persisted status. This was not the actual migration-backed repository test suite.
- PASS — remote diff scope inspection: exactly 10 paths within the approved feature directories and ticket. Static final-newline/trailing-whitespace scan passed on the initial published blobs. A small self-review correction gives the scrollable table a keyboard focus target, improves metric definition-list semantics, and supplies a clear no-action message; browser verification is still NOT RUN.

No full checkout, actual migration-backed tests, React build, browser screenshots, Windows verification or independent human acceptance was available. These checks do not waive required verification. No CI workflow directory was found at the base.

## Windows reproduction (after coordinating integration)

From the main checkout, inspect existing worktrees and branches first. If the proposed branch/worktree do not already exist locally:

```powershell
Set-Location D:\Projects\vsph-leads
git fetch upstream
git fetch origin
git worktree list
git branch --list tct/TCT-016-overview
git worktree add -b tct/TCT-016-overview D:\Projects\vsph-leads-TCT-016 origin/tct/TCT-016-overview
Set-Location D:\Projects\vsph-leads-TCT-016
git status --short
git rev-parse HEAD
py -3.12 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install -e ".[test]"
& $python -m playwright install chromium
Push-Location frontend
npm ci
npm run typecheck
npm run build
Pop-Location
& $python -m pytest tests/features/overview -q
& $python -m pytest -q
git diff --check upstream/main...HEAD
```

Do not recreate or overwrite an existing local branch/worktree. These commands are proposed, not executed on Windows.

## Isolated management demo preparation (requires integrated Overview)

After a successful frontend build and integrated verification, use a new temporary directory, never the operator workspace. The accepted fixture target is the existing Aster Forge seed; the recorded source and audit commands replay synthetic inputs.

```powershell
Set-Location D:\Projects\vsph-leads-TCT-016
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$demo = Join-Path $env:TEMP ("vsph-overview-demo-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $demo -ErrorAction Stop | Out-Null
$db = Join-Path $demo "workspace.sqlite3"
& $python -m vsph_leads.cli --db $db init
Write-Host "Demo database: $db"
& $python -m vsph_leads.cli --db $db import-seed tests/contracts/seed.json
& $python -m vsph_leads.cli --db $db discover-recorded forge --confirm
& $python -m vsph_leads.cli --db $db discover-recorded "forge refresh" --confirm
$company = "8cfa50e0-19b8-518d-90f4-930801a7d103"
& $python -m vsph_leads.cli --db $db audit-recorded $company --fixture healthy --confirm --request-id overview-demo-http
& $python -m vsph_leads.cli --db $db serve
```

Open http://127.0.0.1:8765/. In the integrated dashboard, show the distinct companies and audit counters. Open Aster Forge, enter its Audit section, choose the healthy recorded scenario, save a draft, check the explicit confirmation and start the durable run. The worker is separate: in a second PowerShell window set `$db` to the printed exact temporary path, then run:

```powershell
Set-Location D:\Projects\vsph-leads-TCT-016
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
# $db must be the exact printed temporary demo database path.
& $python -m vsph_leads.cli --db $db run-worker --once
```

Refresh Overview to observe the persisted run and audit changes; inspect the run and open Discover to demonstrate stored filtering and comparison. Stop the local server with Ctrl+C. No model, real network target or real operator database is needed. To show the empty state first, start the server immediately after init and run the preparation commands in a second terminal using the same printed path. Do not present the demo as working until integration and actual browser verification pass.
