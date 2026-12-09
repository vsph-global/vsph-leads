# TCT-016 — Show actionable local research dashboard

- Milestone: M5
- Track: Core
- Status: DONE (on merge)
- Owner: @ThunderKhan
- Branch: `tct/TCT-016-overview`
- Original base: `1e296ca0d2a03219cbb2c1b3de679c870f123f6f`
- Synchronized main: `0adce6a48d2913ad4c29fe65ee8a9f9d70f0b875` (through TCT-017)
- Blocked by: [TCT-011](TCT-011-durable-run.md), [TCT-012](TCT-012-stored-search-compare.md)
- Suggested parallel partner: [TCT-015](TCT-015-qualification.md)
- Shared-file writer: short serialized integration after TCT-015 merged, explicitly requested by owner; no migrations, manifests, global contracts or dependency changes.

## Outcome

Overview displays actual discovered/audited/active-run metrics, stage/failure counts, recent records and next actions using existing read services.

## Write boundary

- `src/vsph_leads/features/overview/**`
- `frontend/src/features/overview/**`
- `tests/features/overview/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Read-only; no dependency on concurrent qualification or speculative metrics.

## Acceptance and verification

- [x] Counts reconcile with scoped distinct records, empty/partial/error and unavailable states; recent leads link to detail; no inference or fake metric. Qualification/review metrics appear only once existing contracts provide them; final integrated journey checks them.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR (evidence recorded in this branch; PR submission remains a maintainer action).

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Feature-local draft authored through the GitHub connector. Actual flat paths: `src/vsph_leads/overview/**`, `frontend/src/overview/**`, `tests/features/overview/**`, and this ticket. PR #23 and PR #22 are merged; upstream/fork main were identical at the recorded base. At the feature-local draft revision, TCT-014 retained the shared-write slot. No shared registrations changed at that revision. See [feature handoff](../../src/vsph_leads/overview/README.md) for metric definitions and integration work.

- Repository baseline and prerequisites: PASS (remote comparison and PR metadata).
- Local Windows worktree, dependency checks, actual SQLite test suite, typecheck, build, browser screenshots and visual review: NOT RUN; local filesystem unavailable and direct Git clone blocked in this environment.
- Production router/shell and exact run navigation: BLOCKED pending serialized shared integration. At that historical revision, no acceptance checkbox was checked and no human acceptance or demo readiness was claimed. No automatic merge.


### Limited connector-only verification

- Executable draft revision: `2f1f6b662251dfd04bddc6ee16637969d09288a8` (isolated checks of unchanged API, service and contract blobs only).
- PASS — exact-blob strict TypeScript API compilation and 10 isolated validator/arithmetic checks; exact-blob Python SQL and contract execution against a schema-shaped in-memory SQLite fixture, 6 assertion groups. Not the repository regression suite or real migration verification.
- PASS — remote write-boundary inspection; initial changed-file whitespace scan. Minor feature-local semantic/focus corrections made after static self-review.
- NOT RUN — locked project install, actual migration-backed pytest, full typecheck/build, integration/browser, visual and Windows verification. Required integration is still BLOCKED by the shared-write slot. See feature README for exact commands and synthetic demo steps. Acceptance remains pending.

### Owner Windows verification and serialized integration

Owner-provided terminal output at `7cf158df84756804fe1154a5999830c4b2a11c47` (through TCT-014): Python 3.12.10, dependency check, Chromium install, locked npm install, typecheck and build PASS; focused 3 passed; compatibility 167 passed, 1 skipped; full 213 passed, 1 skipped; AnyIO deprecation warning; git diff --check PASS. Untracked local .venv and egg-info are not commits. This evidence applies only to that baseline.

TCT-015 merged and fork/upstream synchronized at `a1897d57536874e8dfc7a4ac725f2ae594f228a8`; non-force merge `7e5ab25af4cd14a9bf50334055cc7eb1309dc4ff`. Integrated router and service, workspace view selector, contextual profile section and exact run selection for all three accepted handlers, and qualification read projection in `f741a6515ab3e5514232cbcf578a3827e70f2078`. Root Discover remains the compatibility entry; Overview is available through navigation and ?view=overview. Only additive shared registration and navigation handoffs; no changes to accepted mutation confirmation or schema.

Final integration adds real public API/security and loopback Playwright checks, including empty/error/retry, qualification, contextual links, history, no writes, narrow viewport and screenshots. These new tests and the post-TCT-015 full suite are NOT RUN in the connector-only environment. No screenshots, review, acceptance or merge claimed; leave checkboxes unchecked pending owner execution and review. Qualification read is a separate accepted service snapshot; all latest assessments are pending by the current contract, not a review workflow.

### TCT-017 synchronization

Upstream advanced before the owner's final test run; the script stopped at the synchronization guard, before any new tests. Fork main fast-forwarded to `0adce6a48d2913ad4c29fe65ee8a9f9d70f0b875`. Merge `3efb3449cec20d13ee5ad9140569fc4a8afc1d80` preserved TCT-017 Review tab and backend registration alongside Overview. Latest human disposition and pending decision counts now use stored TCT-017 review records (saved/unsaved are not decisions; approved/rejected/deferred are). Machine qualification outcome is independent. New review regression assertions added; not yet executed. No migration/dependency changes by TCT-016.

### Final Windows verification — 2026-12-09

Owner-supplied terminal output, tested code revision `555436b05ca521c1eeabc8f4ac69f515ece5f4cb`, upstream/fork main `0adce6a48d2913ad4c29fe65ee8a9f9d70f0b875`:

- PASS: fast-forward, ancestry, Python 3.12.10, pip check, npm ci (0 reported vulnerabilities), npm run typecheck, npm run build (65 modules).
- PASS: python -m pytest tests/features/overview -v -ra --basetemp=<isolated evidence directory>: 7 passed in 21.51s, including both actual loopback Playwright tests and review disposition regression.
- PASS: python -m pytest -q -ra: 248 passed, 1 skipped in 145.39s. Skip: tests/features/browser-audit/test_browser_artifacts.py:44, symlink creation unavailable on host. Existing Starlette/AnyIO deprecation warning.
- PASS: git diff --check upstream/main...HEAD; 22 changed files, 1211 insertions, 43 deletions at tested code revision; 0 behind/9 ahead. Local untracked .venv and egg-info are excluded from commits.
- PASS: separate temporary SQLite demo initialized; synthetic seed, recorded broken HTTP audit, qualification (51–81 provisional interval), recorded discovery and loopback Uvicorn startup succeeded.
- At verification time: actual screenshot inspection was unavailable to the agent (console screenshot listing blank despite passing browser tests); human acceptance was then pending. See final acceptance below. PR submission and merge remain maintainer actions. Do not infer live commercial evidence. The follow-up commit changes documentation only; executable verification applies to the revision above.

### Final human acceptance — 2026-12-09

@ThunderKhan explicitly granted final human acceptance of tested code revision `555436b05ca521c1eeabc8f4ac69f515ece5f4cb` and instructed that TCT-016 be marked done. This records owner acceptance, not an assertion of an independent peer review or agent inspection of screenshot files. All required automated checks passed as documented above. Status is DONE (on merge) per the ticket workflow; the single implementation PR still requires submission and human merge. No executable files changed in this closure commit.
