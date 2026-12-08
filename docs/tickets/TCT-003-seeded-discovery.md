# TCT-003 — Import a seed and find it in the local workspace

- Milestone: M1
- Track: Core
- Status: DONE (merged PR #15; final coordinator closure, 2026-12-08)
- Owner: @ThunderKhan
- Branch: `tct/TCT-003-seeded-discovery`
- Base: `15fa8de3a3527906f7ef77348000b96741ac5678`
- Blocked by: [TCT-001](TCT-001-m0-integration.md), [TCT-002](TCT-002-discovery-ux-prototype.md)
- Suggested parallel partner: [TCT-004](TCT-004-a2ui-feasibility.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

First real vertical slice: initialize SQLite, import one synthetic seed via shared CLI/API service, browse it in Discover and reload after restart. Establish minimal extension seams exercised by this path.

## Write boundary

- `src/vsph_leads/**`
- `frontend/**`
- `tests/**`
- `migrations/**`
- `config/**`
- `scripts/**`
- `pyproject.toml`
- `uv.lock`
- `.github/workflows/**`
- `alembic.ini`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Only start after affirmative M0 gate. One intentional shared-foundation slice, no speculative platform/framework.

## Acceptance and verification

Current disposition: accepted and closed for the restricted synthetic seed scope. The historical reports below are retained for traceability; their outstanding-gate statements are superseded by the final closure addendum. TCT-003 is no longer a dependency blocker for TCT-005 or TCT-006.

- [x] Clean setup, migration, CLI/API/UI round-trip, validation, deduplication, provenance, stable IDs and local Host/Origin/CSRF; green checks. Freeze feature router/client/worker registration convention, evidence/identity read DTO, migration ownership and dependency versions; publish contract fixtures in tests/contracts. No placeholder pages for all features.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [04_TRD.md](../04_TRD.md), [05_architecture.md](../05_architecture.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Owner, branch/base and implementation/test evidence are recorded below. Review and integration remain pending. Update this record in the implementation PR only; see [workflow](README.md).

## Implementation and review evidence — 2026-12-07

Prerequisites: TCT-002 accepted/merged #14; TCT-001 merged #13 and accepted through the coordinator's restricted M0 GO at the exact base above. Explicit scope exception: reconcile only TCT-001 ticket and M0 report in this PR. TCT-004 uses its separate prototype branch; no shared-path edits by TCT-004 authorized.

Implemented backend and frontend source for the synthetic manual-seed tracer bullet. FastAPI and CLI share DiscoveryService. Seed JSON supports nullable name/website/location/industry/source, mandatory usable identity hint, explicit attribution and synthetic .test URLs only; no network resolution or crawling. Exact normalized full-seed UUIDv5 is provisional unresolved seed identity, not canonical business matching; changed fields/source yield separate unresolved records. Transactional SQLite insert with unique IDs and FK, Alembic 0001_seed, immutable seed evidence with UTC time and stable evidence ID. Stored lookup bounded q/limit/offset, escaped literal search, deterministic order. Unknown fields remain null; website candidate_unverified vs not_discovered; no claim of official website or lead qualification. API errors include code/message/correlation ID. Fixed 127.0.0.1:8765 same-origin UI, exact Host/Origin, mutation CSRF token, JSON/body limit and CSP; no CORS or proxy headers. Standard-library argparse replaces proposed Typer for minimal dependency count. Development checkout is required (editable install); standalone wheel packaging deferred.

### Shared seams
- Feature-local backend: discovery/contracts.py, service.py, router.py. Register explicit APIRouter in app.py. CLI calls the same service. IdentityRead and EvidenceRead are initial read contracts; nullable/unknown values and stable opaque IDs must survive later additive evolution. Do not import feature-private table objects from other features.
- Frontend: main.tsx renders Discover at root; feature-local typed API client in discovery/api.ts validates responses. Add real routes/clients only as feature slices require, no placeholder navigation. Future worker: feature-local typed handler registered explicitly by a central dispatcher in TCT-011; no worker or placeholder registry now.
- Single Alembic revision chain under migrations/versions; serialize shared migration writer; update supported schema revision with additive migration and upgrade/restore verification. Initial migration is non-destructive; downgrade intentionally refused. Do not alter 0001 after integration.
- Contract fixtures: tests/contracts/seed.json and import-result.json; fixed representative timestamp substituted only for equality, actual UTC checked by test. Later TCT-005/TCT-006 consume these IDs/read semantics, add explicit source-qualified alias/canonical identity logic and evidence detail; no automatic fuzzy merge. Contract approval pending production review.
- Python direct versions pinned in pyproject; frontend direct versions pinned in package.json. Transitive uv/npm locks were initially blocked in the sandbox; both now published and Windows locked installs and Vite/React build verified (see dated follow-up). CI and review remain pending. No external fonts or runtime fetch outside loopback.

### Actual verification
Linux Python 3.13.5, preinstalled FastAPI 0.128.2, Pydantic 2.13.5, SQLAlchemy 2.0.50, Alembic 1.18.4, Uvicorn 0.48.0, pytest 9.0.2, HTTPX 0.28.1. Isolated reconstructed application source (not full Git checkout); direct Git DNS blocked. Red first test failed ModuleNotFoundError, then green. Latest python -m pytest -q: **4 passed, 1 skipped** (browser requires built frontend). Tests cover CLI/API round-trip, duplicate, stable IDs and fixture, new API import, distinct similar-name records, UTC provenance, invalid input, missing result, query bounds/literal wildcard, migration rerun, Host/Origin/CSRF malformed token and body-limit rejection, new app instance and separate CLI process persistence. Compileall PASS; local staged diff check PASS. Exact-byte remote blob comparison to be performed at handoff. No independent review. Fresh original M0 suites NOT RUN in this session (untouched; earlier accepted evidence preserved).
- BLOCKED: uv lock --offline (alembic missing cache); npm install --package-lock-only --offline --ignore-scripts --no-audit --no-fund (@types/react missing cache); DNS unavailable. No invented locks.
- NOT RUN: clean dependency installation, Python lint/type checks, frontend typecheck/build, real browser flow, Windows, migration backup/restore, concurrent import/load tests, comprehensive accessibility audit. Browser test prepared to run against real loopback API and temporary database; skipped locally.
- Risk: exact seed identity is not verified real-world company identity; duplicate variations intentionally remain distinct; SQLite read count/page are not a snapshot under concurrent writers; query offset cap 10000; local CSRF protection is against hostile browser origins, not hostile local processes. No full security certification. Review startup/migration failure recovery, package compatibility and input bounds before acceptance. No production-readiness claim.

### Windows verification and demo (from isolated checkout)

```powershell
uv lock
uv sync --locked --extra test
Push-Location frontend
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci
npm run typecheck
npm run build
Pop-Location
uv run playwright install chromium
uv run pytest -q
uv run python -m compileall -q src migrations tests
```

Inspect actual results; do not count browser skip as PASS. Commit generated uv.lock and frontend/package-lock.json in this same branch/PR after reviewing dependencies, then repeat locked installation. Add/execute lint/type/CI and migration review in same PR. Set an isolated demo DB:
```powershell
$env:VSPH_LEADS_DB = Join-Path $env:TEMP ("vsph-seed-" + [guid]::NewGuid() + ".sqlite3")
uv run vsph-leads init
uv run vsph-leads import-seed tests/contracts/seed.json
uv run vsph-leads search Aster
uv run vsph-leads serve
```
Open http://127.0.0.1:8765/; search Aster, inspect evidence, stop and restart serve and confirm same ID. API GET /api/companies?q=Aster, GET /api/companies/{id}; POST /api/companies/import requires Origin http://127.0.0.1:8765, X-CSRF-Token from GET /api/session and JSON body. Use synthetic test DB only. No public bind. 

Skills actually read: implement, tdd, verification-before-completion. Self-review only; independent human risk review or exact-revision scoped coordinator risk acceptance required, and technical checks cannot be waived. All TCT-003 acceptance boxes remain unchecked until missing evidence is obtained. TCT-005/TCT-006 remain dependency-gated. One PR only; no merge.

## Windows verification follow-up — 2026-12-08

Owner @ThunderKhan supplied terminal evidence from the isolated Windows PowerShell 5.1 worktree `D:\Projects\vsph-leads-TCT-003`, Python 3.12.10, uv 0.12.13. Initial application revision `1d5fb1f12957264e8642136284758ad797d349a4`; dependency fix and lockfiles subsequently committed and pushed as `9f2eaa5ddb1be6a886718fa4132f171a9e8de9e0`. Tests of the final dependency set ran before the three-file commit, and the M0 regression suites ran after that commit. This is owner-reported execution with inspected terminal transcripts, not a separate Windows execution by the agent.

- Initial `uv lock` / `uv sync --locked --extra test`: PASS, 30 packages; npm lock generation / `npm ci`: PASS, 21 installed packages; initial full npm audit identified Vite's high-severity advisory group, including Windows-specific risks. Production-only audit reported zero known vulnerabilities.
- Targeted remediation: `npm install --save-dev --save-exact vite@6.4.6`, then `npm ci`, `npm audit`, `npm audit --omit=dev`: PASS, both audits report zero known vulnerabilities. No forced upgrade. This is npm advisory coverage at test time, not a general security certification or Python dependency audit.
- `npm run typecheck` and `npm run build`: PASS (Vite 6.4.6; 30 modules; build 776 ms; JS 193.81 kB / gzip 61.16 kB). `uv sync --locked --extra test`: PASS; `uv run pytest -q`: 5 passed, 0 skipped, 20.67 s, one Starlette/AnyIO deprecation warning; `uv run python -m compileall -q src migrations tests`: PASS. Initial browser and CLI demo showed successful initialization, seed import, matching search, actual Uvicorn startup, static assets and GET /api/companies HTTP 200. Automated Playwright covers keyboard/focus, responsive narrow viewport, empty and failure state, reload and no external HTTP requests. Browser favicon 404 is cosmetic. Manual Windows server stop/restart was not shown in the provided log; restart is covered by backend/app and separate CLI process tests and the earlier Linux real HTTP restart check.
- `uv run python -B spikes/m0/integration/integration.py`: completed synthetic replay, 24 child invocations (19 exit 0, two source failures exit 3, two intentional interruptions exit 75, one budget stop exit 1); all seven mock investigations report zero paid requests, recorded audit live_requests=0. Parent exit code not explicitly printed; no traceback or unexpected failure visible. No claim of live provider/source quality.
- Regression suites from `spikes/m0/{integration,runtime,website,contacts}` with `uv run python -B -m unittest discover -s tests -v`: 10/10 (0.002 s), 15/15 (5.442 s), 20/20 (0.345 s), 25/25 (1.153 s), all OK. `uv run python -B -m pytest spikes/m0/discovery/tests -q`: 20/20 (0.11 s). Combined M0 90/90; application 5/5; 95 passing tests across six suites, not counting the standalone replay as a test.
- `git diff --cached --check`: PASS for dependency commit. `src/vsph_leads.egg-info/` generated by editable install was left untracked, not committed.
- Remote verification by agent: upstream and fork main both `15fa8de3a3527906f7ef77348000b96741ac5678`; branch at tested `9f2eaa5ddb1be6a886718fa4132f171a9e8de9e0` two commits ahead and zero behind; 33 changed paths, all within authorized scope including two explicitly approved historical reconciliation files. Package manifest and npm lock agree on exact Vite 6.4.6. All 71 non-root npm lock entries use official npm registry URLs and have integrity hashes (optional platform packages included); install-script flags present for esbuild and optional fsevents. uv lock lists 30 packages including editable local application, registry PyPI only. Full transitive license/install-script code inspection and Python advisory audit not performed.

Earlier sandbox failures and skipped browser check above are historical; Windows evidence supersedes those setup/build/test blockers. Do not reinterpret the prior incomplete run as a pass. Required independent human risk review (or explicit exact-revision narrow coordinator acceptance) remains pending, as do any applicable formatter/lint/Python static typing, CI, isolated migration backup/restore and concurrency/recovery evidence. No configured lint/type/CI gate exists in the current manifests; do not claim green CI or invent a lint result. The exact seed identity and SQLite count/page consistency limitations remain. Do not mark DONE or merge until outstanding applicable technical checks and human acceptance are recorded. This dated evidence is a documentation-only update to the existing implementation branch, not a standalone PR.

## Historical coordinator-directed status — 2026-12-08 (superseded by final closure)

At owner/coordinator @ThunderKhan's explicit direction, change the proposed ticket status from IN_REVIEW to DONE (on merge) in this implementation branch. This is an administrative status instruction for the single implementation PR, not a statement that the PR has merged, all acceptance checks passed, or that independent human risk review occurred. The tested code remains `9f2eaa5ddb1be6a886718fa4132f171a9e8de9e0`; the preceding evidence-only revision is `60d8886a772e7506889dc87dd0eddc8b65d7223b`. The recorded 95 passing tests and zero known npm advisories are unchanged. Outstanding applicable static quality/CI, migration backup/restore, concurrent-write recovery, and risk acceptance remain open as documented above. The status label is set in advance at the owner's request; this deviates from the normal evidence-before-DONE sequence in the tracker. No technical check is waived, no acceptance box is falsely marked, and no merge or successor authorization is implied. Merge remains subject to the documented gates and human maintainer action.

## Final coordinator closure — 2026-12-08

**DONE.** PR #15 is merged at `f71e839e6eb89eacaf21266f8e814bd94f53a378`; the merged foundation was verified at upstream base `6e6ddf9564998b6ded6f79f27324f691362cf753`. The coordinator @ThunderKhan expressly directed final closure of TCT-003 and removal of its outstanding dependency gate in this otherwise-needed TCT-005 implementation PR. This is scoped coordinator acceptance for local synthetic development, not a submitted independent human review of PR #15.

Evidence supporting closure: original Windows locked setup/build/typecheck and 5/5 application tests (including the seed browser flow), plus 90/90 M0 regressions as recorded above. On the TCT-005 implementation revision `f2d5957967a61ab3ab24a4eb2abcdf3112079600`, the owner supplied Windows terminal evidence of 22/22 application tests and 90/90 M0 regressions. The successor suite includes six seed recovery tests (backup/restore, concurrent duplicate/distinct imports, transaction rollback and retry, writer timeout recovery, orphan evidence rejection) and an upgrade test from the original `0001_seed` schema preserving the original seed ID and evidence. The recovery and upgrade tests ran on the successor schema, not retroactively on the historical Windows revision. The previously recorded original-schema Linux recovery results and these successor tests together address the remaining seed persistence concern. The old status instructions that kept successors gated are historical and no longer operative. TCT-003 is closed; do not reopen it solely for these historical pending statements.

Residual limitations remain explicit: no configured Python lint/static-type or CI gate was run, no independent submitted human review is claimed, no real provider/source quality or operator-data migration is asserted. These are not invented passes or blanket risk waivers. Restricted M0 authorization remains unchanged. Future migrations, identity and source-policy changes require their own verification and review.
