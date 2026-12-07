# TCT-003 — Import a seed and find it in the local workspace

- Milestone: M1
- Track: Core
- Status: IN_REVIEW (partial; technical checks and human review pending)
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

- [ ] Clean setup, migration, CLI/API/UI round-trip, validation, deduplication, provenance, stable IDs and local Host/Origin/CSRF; green checks. Freeze feature router/client/worker registration convention, evidence/identity read DTO, migration ownership and dependency versions; publish contract fixtures in tests/contracts. No placeholder pages for all features.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [04_TRD.md](../04_TRD.md), [05_architecture.md](../05_architecture.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).

## Implementation and review evidence — 2026-12-07

Prerequisites: TCT-002 accepted/merged #14; TCT-001 merged #13 and accepted through the coordinator's restricted M0 GO at the exact base above. Explicit scope exception: reconcile only TCT-001 ticket and M0 report in this PR. TCT-004 uses its separate prototype branch; no shared-path edits by TCT-004 authorized.

Implemented backend and frontend source for the synthetic manual-seed tracer bullet. FastAPI and CLI share DiscoveryService. Seed JSON supports nullable name/website/location/industry/source, mandatory usable identity hint, explicit attribution and synthetic .test URLs only; no network resolution or crawling. Exact normalized full-seed UUIDv5 is provisional unresolved seed identity, not canonical business matching; changed fields/source yield separate unresolved records. Transactional SQLite insert with unique IDs and FK, Alembic 0001_seed, immutable seed evidence with UTC time and stable evidence ID. Stored lookup bounded q/limit/offset, escaped literal search, deterministic order. Unknown fields remain null; website candidate_unverified vs not_discovered; no claim of official website or lead qualification. API errors include code/message/correlation ID. Fixed 127.0.0.1:8765 same-origin UI, exact Host/Origin, mutation CSRF token, JSON/body limit and CSP; no CORS or proxy headers. Standard-library argparse replaces proposed Typer for minimal dependency count. Development checkout is required (editable install); standalone wheel packaging deferred.

### Shared seams
- Feature-local backend: discovery/contracts.py, service.py, router.py. Register explicit APIRouter in app.py. CLI calls the same service. IdentityRead and EvidenceRead are initial read contracts; nullable/unknown values and stable opaque IDs must survive later additive evolution. Do not import feature-private table objects from other features.
- Frontend: main.tsx renders Discover at root; feature-local typed API client in discovery/api.ts validates responses. Add real routes/clients only as feature slices require, no placeholder navigation. Future worker: feature-local typed handler registered explicitly by a central dispatcher in TCT-011; no worker or placeholder registry now.
- Single Alembic revision chain under migrations/versions; serialize shared migration writer; update supported schema revision with additive migration and upgrade/restore verification. Initial migration is non-destructive; downgrade intentionally refused. Do not alter 0001 after integration.
- Contract fixtures: tests/contracts/seed.json and import-result.json; fixed representative timestamp substituted only for equality, actual UTC checked by test. Later TCT-005/TCT-006 consume these IDs/read semantics, add explicit source-qualified alias/canonical identity logic and evidence detail; no automatic fuzzy merge. Contract approval pending production review.
- Python direct versions pinned in pyproject; frontend direct versions pinned in package.json. Transitive uv/npm locks not generated (offline registry/cache failure); cannot claim clean or reproducible locked install. Initial dependency choices, including Vite/React compatibility, require Windows/CI validation. No external fonts or runtime fetch outside loopback.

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
