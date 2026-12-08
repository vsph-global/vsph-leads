# TCT-006 — Inspect a stored company and its provenance

- Milestone: M1
- Track: Core
- Status: DONE (on merge)
- Owner: @ThunderKhan
- Branch: `tct/TCT-006-company-profile`
- Base: `6e6ddf9564998b6ded6f79f27324f691362cf753`
- Prerequisite: [TCT-003](TCT-003-seeded-discovery.md) — DONE; scoped synthetic closure recorded upstream.
- Suggested parallel partner: [TCT-005](TCT-005-source-discovery.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Open selected stored company in contextual detail with identity, official site status, source evidence and history; preserve search/scroll and deep-link by ID.

## Write boundary

- `src/vsph_leads/features/company_profile/**`
- `frontend/src/company-profile/**` (actual flat feature organization)
- `tests/features/company-profile/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Read existing identity/evidence only; no migrations or changes to source discovery.

## Acceptance and verification

- [x] Seed fixture from TCT-003 renders; invalid/missing/cross-entity IDs; no new inference or fetch; unknowns visible; keyboard focus and back restore; read-only DTO contract.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).

## Partial implementation evidence — 2026-12-08

Explicit coordinator assignment authorizes feature-local development only; TCT-005 retains the shared writer slot. TCT-003 merged #15 with Windows 5 application and 90 M0 regression tests recorded, but its DONE label did not resolve outstanding formal contract approval, applicable migration recovery/concurrency evidence or human risk acceptance. Restricted M0 GO remains local synthetic only. This ticket does not amend historical evidence. Reproduce current single-seed read without treating outstanding foundation risk as accepted; combined contract and coordinator disposition remain required before integration. The current inner join and unique seed_evidence.company_id mean the baseline does not demonstrate multi-observation or orphan recovery.

- Feature-local code under frontend/src/company-profile (matches existing flat discovery feature): typed GET by stable opaque ID, explicit invalid/missing/not-found/error states, evidence ownership/duplicate/status validation, UTC time, cancellation, and additive-field compatibility. Overview, Evidence and History use stored records only, URLs as inert text, Audit/Contacts explicitly unavailable. React request keyed by ID, feature-local responsive styles. No backend/schema/manifests changes.
- URL helpers and history adapter preserve search/page and return focus/scroll metadata; actual DOM restoration requires the shared Discover integration. Existing Discover.tsx remains unchanged; no production profile or deep-link journey is claimed yet. No new research, paid calls, source fetches or external data transfer.
- Reconstructed nine upstream backend files/seed verified identical Git blob hashes at base; Linux Python 3.13.5 (FastAPI 0.128.2, Pydantic 2.13.5, SQLAlchemy 2.0.50, Alembic 1.18.4, pytest 9.0.2, HTTPX 0.28.1): PYTHONPATH=src python -m pytest -q tests/features/company-profile/test_read.py: 1 passed. Covers persisted seed exact ID and evidence ID, UTC, unknowns, search, second company, 404 and Host check, restart via fresh app lifespan. No full checkout.
- Node 22.16.0 / global TypeScript 5.8.3: strict standalone compilation of profile.ts/navigation.ts, then node --test tests/features/company-profile/profile.test.cjs with PROFILE_MODULE set to compiled company-profile/profile.js: 8 passed, 0 failed. Includes local fetch contract, rejected foreign/duplicate evidence, malformed IDs, unknown status, empty evidence, cancellation and simulated history transitions. This is not an integrated browser test. React TSX syntax-only transpile passed; full locked frontend typecheck/build and browser runs BLOCKED by unavailable React/Vite packages and GitHub DNS in sandbox. No screenshot or visual acceptance claimed.
- Remote branch created from synchronized base. First feature commit 2e7d861bc5fa10ce1de2a2649afa7524255fdccf; remote blob hashes match local four files. Current revision adds navigation, focused tests and this record; compare/diff and final review follow. Local Windows checkout and locked installs NOT RUN. No shared tracker or historical edits.
- Skills read: implement, tdd, verification-before-completion (repository vendored); no scripts installed/run. Independent human review pending. Formal acceptance checkboxes remain unchecked.

### Windows reproduction (from isolated feature checkout)
```powershell
uv sync --locked --extra test
uv run pytest -q tests/features/company-profile/test_read.py
Push-Location frontend
npm ci
npm run typecheck
npm run build
$build = Join-Path $env:TEMP ("vsph-profile-" + [guid]::NewGuid())
& .\node_modules\.bin\tsc.cmd --target ES2022 --module commonjs --lib ES2022,DOM --strict --noUnusedLocals --noUnusedParameters --outDir $build src/company-profile/profile.ts src/company-profile/navigation.ts
Pop-Location
$env:PROFILE_MODULE = Join-Path $build "company-profile\profile.js"
node --test tests/features/company-profile/profile.test.cjs
Remove-Item Env:PROFILE_MODULE
```
Do not interpret the existing Discover UI build as an integrated profile demonstration. Next: coordinator resolve narrow read-contract disposition and serialize the Discover integration with TCT-005, run actual locked build and browser/regression tests, record screenshots and review within the same PR. No merge.

## Post-TCT-005 integration — 2026-12-08

Synchronized at `e9708b9e4c9e779b0f8078917388c5c57b57c517` incorporating upstream `677960d53ca3a9c547b49e0cd874a5a41eadfd24`. TCT-003 is now closed under scoped synthetic coordinator acceptance; historical dependency block superseded. Coordinator directed continuation after TCT-005 merge; serialized integration limited to Discover.tsx and one existing browser regression expectation for persisted query. No open upstream PRs at inspection; unseen local work not independently visible. No backend/schema/contract/manifest change.

Consume optional source_details and validate recorded observation ownership, IDs, timestamp, fields, enum values and duplicates; keep original seed compatible. Show stored identity/website resolution without upgrading verification, each observation's original facts, alias claim, run/source/candidate IDs, attribution, policy, and recorded timestamps. Combined observation timeline is newest first; no inferred audit events. Existing source replay preserved; profile opens via GET by stable ID, not via list object. URL search/page/selection and result focus/scroll connected to history. Search survives reload; adjusted one existing recorded-source browser expectation to reflect intended behavior. No source fetching or acquisition triggered by profile.

New tests are included; combined locked build, real browser, full regression and independent review remain pending until executed. No acceptance checkbox closed based on implementation alone. No merge.

### Focused verification at `0f9c26b4601cbbac9d9558a913dc2239a00b48b7`

Linux sandbox reconstructed current source subset, not a full Git checkout. Verified exact Git blob hashes for profile.ts, navigation.ts, profile.test.cjs and recorded-company.json; used current Company/Evidence/SourceDetails TypeScript interfaces extracted from discovery/api.ts, not full frontend compilation. Node 22.16.0 / global TypeScript 5.8.3 strict compilation (ES2022, commonjs, ES2022/DOM, noUnusedLocals/noUnusedParameters) of profile.ts/navigation.ts: PASS; PROFILE_MODULE pointing to compiled profile.js, node --test tests/features/company-profile/profile.test.cjs: **10 passed, 0 failed, 0 skipped**. Covers real representative recorded fixture, stable GET, error/abort states, foreign/duplicate/malformed observation rejection and simulated history. Not a DOM/browser test.

Reconstructed and verified exact Git blob hashes for app.py, db.py, contracts.py, router.py, service.py, source.py, alembic.ini, migrations/env.py, both migration files, seed.json, recorded-company.json and test_read.py. Linux Python 3.13.5 with available installed dependencies: PYTHONPATH=src python -m pytest -q tests/features/company-profile/test_read.py: **2 passed in 0.91 s**. Real isolated SQLite/API: seed and sourced records, exact stored IDs, fixture parity, refresh produces identity and website ambiguity, all old observations retained, restart and negative ID/Host cases. compileall of reconstructed src/migrations/profile tests passed (not the full repository). No operator DB or external requests.

Combined browser regression added at dedicated port 18767: seed and sourced detail GET, evidence/history, deep link, search/page/focus/scroll restoration, reload and browser history, bad/foreign records, retry, no browser writes or external requests. NOT RUN. Full locked frontend install/typecheck/build and all browser suites remain blocked here by unavailable frontend dependency cache and DNS; no screenshot or visual acceptance claimed. No full regression/M0 rerun or independent human review claimed. Existing TCT-005 recorded-source browser expectation changes from reset-to-all on reload to preserve active query; no other discovery behavior intentionally changed. Remote comparison before this documentation-only update: 9 changed paths, zero behind current main, no backend/migration/manifests/global styles edits. Keep IN_REVIEW; do not merge.

Windows: fetch and fast-forward existing isolated feature branch, use previously listed locked setup, Node focused test commands, then run `uv run playwright install chromium`, `uv run pytest -q`, `uv run python -m compileall -q src migrations tests`, `git diff --check upstream/main...HEAD`. Review actual browser outputs and independent human acceptance before closure. Previous pre-TCT-005 integration patch is superseded; do not apply it.

### Windows verification and collection fix — 2026-12-08

Owner-provided PowerShell transcript at `f044d01f59ac1a74682c9421d5116fc7f9067513`: locked uv setup PASS (30 packages, hardlink fallback warning), npm ci PASS (21 packages, 0 known npm vulnerabilities reported), full TypeScript typecheck PASS, Vite production build PASS (35 modules, 736 ms), strict focused compilation PASS and Node tests 10/10 PASS (159.95 ms). Python compileall and git diff --check produced no errors. Pytest stopped at collection, before any test execution, because the new profile browser test and existing tests/test_browser.py shared a module basename. Rename only the new test to test_company_profile_browser.py (same blob); no global pytest config change. Combined suite must be rerun; no browser screenshots generated. Manual isolated CLI demo initialized, imported seed, replayed forge (3 candidates / 2 distinct company IDs) and forge refresh (same existing company ID); server and initial page/assets/list GET returned 200. No detail interaction shown in transcript. One Starlette/AnyIO deprecation warning. Full regression and independent review remain pending. No merge.

### Combined Windows verification — 2026-12-08

Owner @ThunderKhan supplied the terminal transcript at tested revision `5d2ef410b584df0e2df1ec70ba629eb6d2731c36` in the isolated TCT-006 worktree. This is inspected owner execution evidence, not a separate Windows run by the agent. The test rename was a 100% rename with no test logic change. The earlier successful locked setup, build, strict TypeScript checks and 10/10 Node tests at f044d01 remain applicable because the intervening revision changes only the Python test filename and ticket documentation.

- `uv run pytest --collect-only -q`: 25 collected in 1.03 s; naming conflict resolved.
- `uv run pytest -q --basetemp $testDir`: **25 passed, 0 failed, 0 skipped in 28.94 s**. All three real loopback browser suites executed. Three TCT-006 tests and 22 existing application tests pass; with 10 Node tests, 35 passing tests across both suites (no double-count of prior focused API results). One existing Starlette/AnyIO deprecation warning.
- `uv run python -m compileall -q src migrations tests` and `git diff --check upstream/main...HEAD`: no errors reported.
- The test output directory lists desktop-evidence.png (72836 bytes), narrow-overview.png (37271 bytes), recorded-provenance.png (73932 bytes). Screenshot generation verified from transcript; pixels not supplied or visually reviewed. Automated browser assertions cover stored read-only GET, seed/recorded provenance, identity/site ambiguity, timestamps, invalid/missing/foreign data, retry, search/page/focus/scroll restoration, back/forward/reload, narrow viewport overflow, and no external requests or browser writes in tested profile flow.
- Remote verification: upstream and fork main identical at 677960d53ca3a9c547b49e0cd874a5a41eadfd24; tested branch seven commits ahead, zero behind; **ten** changed paths (ticket, four profile frontend files, Discover.tsx, three profile test files, and existing recorded browser test). Scope is limited to profile implementation/tests, its ticket, coordinated Discover integration and corresponding reload expectation in TCT-005's browser regression. No backend/migration/manifest/global styles or live source changes.
- Agent review of the implementation and published comparison: no blocking defect identified for the tested synthetic slice. Profile represents a snapshot from its GET; no real-time update guarantee. No full assistive-technology walkthrough, visual screenshot acceptance, configured CI/lint result, fresh M0 suite run or independent human review claimed. Earlier M0 verification belongs to TCT-005; application changes here do not edit M0. The current automated application checks are complete; coordinator acceptance and single PR publication remain pending. GitHub draft PR creation previously returned 403. Keep IN_REVIEW; no automatic merge. Earlier pending combined verification statements are superseded by the actual Windows results above.

### Coordinator acceptance and closure — 2026-12-08

**DONE (on merge).** Owner/coordinator @ThunderKhan explicitly directed setting TCT-006 to DONE and publishing the status commit to the existing branch for maintainer merge. Record this as scoped coordinator acceptance of the tested read-only synthetic company-profile slice, not independent peer review or blanket production-risk acceptance. All application acceptance checks above are satisfied by the recorded Windows evidence at `5d2ef410b584df0e2df1ec70ba629eb6d2731c36` (25 Python application tests, including three browser suites; 10 Node tests against unchanged frontend code at f044d01). The subsequent verification and closure commits are documentation-only. The single implementation PR is [#18](https://github.com/vsph-global/vsph-leads/pull/18), confirmed open against official main before this update. Previous IN_REVIEW, PR creation permission blocker and pending coordinator acceptance statements are historical and superseded by this entry. Residual verification boundaries remain as documented; no additional technical blocker is identified for this bounded slice. TCT-006 dependency is satisfied upon actual maintainer merge; successors still require their own prerequisites, scope and authorization. No merge performed by the agent.
