# TCT-016 Overview — integration boundary

Integrated against accepted main through TCT-017. The shared writer slot was used for the minimal registration/navigation handoff only after the owner confirmed TCT-015 merged. Final Windows and browser verification passed; owner acceptance recorded on 2026-12-09.

## Read contract

GET /api/overview returns exact workspace-wide distinct company and audit/run status counts, up to eight recent companies, eight active runs and eight terminal runs. Captured evidence counts distinct companies with a measured-fixture HTTP observation or a stored browser capture. It does not count unmeasured HTTP rows as captured evidence. Audit attempts count every persisted HTTP/browser audit, including blocked/error. Run counts are based on runs.status, not jobs, durations or event guesses. Recent activity is the maximum recorded source, seed or audit timestamp, with company ID tie-break. Run ordering is updated_at descending, ID ascending. Counts and membership share a SQLite read transaction; accepted detail reads use separate short transactions, with a separate timestamp. Qualification uses the accepted latest-per-opportunity page (bounded top eight, total, pending review count based on latest TCT-017 disposition; saved/unsaved/no disposition count as pending decisions), with its own read timestamp. No inferred contact or sales metrics. Unknown is null for missing audit records/times.

## Integrated public seam

- GET /api/overview, using the existing local Host/Origin middleware and database error handling.
- Root Discover remains backward-compatible; the workspace navigation opens `/?view=overview`. Search query, offset and session selection are preserved. Overview company links open the requested profile section; run links use the stored handler and exact run ID, validated by the existing handler-specific clients before any stream begins.
- Qualification uses the accepted TCT-015 service; latest assessment per opportunity; current human disposition from TCT-017 is shown separately; no speculative score or sale probability.
- Navigation reads only; existing confirmation controls and independent worker remain unchanged. Browser history restores the surface, and switching companies clears stale section/run links.
- Owner's baseline Windows test results: 213 passed, 1 skipped at 7cf158d (before TCT-015 and integration). See final Windows execution evidence below for post-integration verification.

## Isolated verification at implementation commit

The connector-only implementation commit is `2f1f6b662251dfd04bddc6ee16637969d09288a8`. Published blobs were copied into an isolated Linux scratch directory and verified with `git hash-object` before executing these limited checks:

- PASS — `tsc --strict --target ES2022 --lib ES2022,DOM --module commonjs --outDir out api.ts` (TypeScript 5.8.3, exact blob `d1cf61ac72c2da94559bcee2ffa49b071c8e8a7e`); seven Node validator cases and three count arithmetic assertions passed. Not the React production build.
- PASS — exact `service.py` and `contracts.py` blobs `767125086aebbd2eada63ec6c770feb43b639deb` and `c0a4ac13e5a27233bc5bf370c5562968c738c3cc` exercised via Python 3.13.5, SQLAlchemy 2.0.50 and Pydantic 2.13.5 on in-memory SQLite with schema-shaped tables and import doubles for unavailable accepted services. Six assertion groups passed: empty workspace, distinct company/evidence counts, all eight run statuses/stage outcomes, bounded recent company ordering, run/event projection and rejection of unknown persisted status. This was not the actual migration-backed repository test suite.
- PASS — remote diff scope inspection: exactly 10 paths within the approved feature directories and ticket. Static final-newline/trailing-whitespace scan passed on the initial published blobs. A small self-review correction gives the scrollable table a keyboard focus target, improves metric definition-list semantics, and supplies a clear no-action message; browser verification is still NOT RUN.

At the original connector-only revision no full checkout, actual migration-backed tests, React build, browser screenshots, Windows verification or independent human acceptance was available. These checks do not waive required verification. No CI workflow directory was found at the base.

## Windows reproduction (integrated branch)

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

Open http://127.0.0.1:8765/?view=overview. In the integrated dashboard, show the distinct companies and audit counters. Open Aster Forge, enter its Audit section, choose the healthy recorded scenario, save a draft, check the explicit confirmation and start the durable run. The worker is separate: in a second PowerShell window set `$db` to the printed exact temporary path, then run:

```powershell
Set-Location D:\Projects\vsph-leads-TCT-016
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
# $db must be the exact printed temporary demo database path.
& $python -m vsph_leads.cli --db $db run-worker --once
```

Refresh Overview to observe the persisted run and audit changes; inspect the run and open Discover to demonstrate stored filtering and comparison. Stop the local server with Ctrl+C. No model, real network target or real operator database is needed. To show the empty state first, start the server immediately after init and run the preparation commands in a second terminal using the same printed path. Do not present the demo as working until integration and actual browser verification pass.

Review counts and displayed dispositions share a read transaction separate from the ranking read. If the opportunity total changes between the two reads, the API returns unavailable rather than reporting an inconsistent total. Approve/reject/defer are recorded decisions, not a change to machine qualification; saved/unsaved alone are pending under this latest-disposition interpretation.

## Final Windows execution evidence (2026-12-09)

Owner supplied successful Windows output at `555436b05ca521c1eeabc8f4ac69f515ece5f4cb`: 7 focused tests (including 2 actual browser tests), 248 full-suite passes, 1 host symlink skip, 1 existing dependency deprecation warning. Typecheck, production build and Git diff check passed. A separate synthetic demo DB and loopback server started successfully. Screenshot listing was blank in the supplied console output; agent PNG inspection was not performed. The owner subsequently granted explicit final human acceptance on 2026-12-09. Ticket status is DONE (on merge); maintainer PR submission and merge remain pending. See ticket for detailed evidence. This supersedes earlier NOT RUN statements for this tested revision only.
