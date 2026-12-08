# TCT-008 — Select a research skill and preview its effective plan

- Milestone: M2
- Track: Core
- Status: DONE
- Owner: @ThunderKhan
- Branch: `tct/TCT-008-skill-draft`
- Base: `73ecc5f2d4f1e9490bf8c35ca2f13c42a5fb3bcb`
- Blocked by: [TCT-003](TCT-003-seeded-discovery.md), [TCT-006](TCT-006-company-profile.md)
- Suggested parallel partner: [TCT-007](TCT-007-http-audit.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Render the skill launcher and configure typed targeting/source/provider/limits with deterministic validation and preview; unavailable capabilities explain why.

## Write boundary

- `src/vsph_leads/skill_draft/**` (actual flat package structure)
- `frontend/src/skill-draft/**` (actual flat feature structure)
- `tests/features/skill-draft/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No duplicate run engine, no shared migration; reuse existing configuration contracts.

## Acceptance and verification

- [x] Registry version/typed schema; invalid or unavailable inputs denied; read-only preview no inference or execution; explicit start disabled until run service is available; frozen draft DTO fixture shared with worker.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [15_SKILLS.md](../15_SKILLS.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [04_TRD.md](../04_TRD.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implementation and integrated technical verification complete; owner accepted TCT-008 on 2026-12-08. See the chronological evidence below. Historical pending/blocked statements are superseded by the final verification and acceptance record.

## Feature-local implementation evidence — 2026-12-08

Coordinator explicitly assigned TCT-008 and accepted its direct prerequisites (TCT-003 and TCT-006); TCT-005's historical administrative status does not block work. No predecessor ticket was edited. At initial and repeated inspection, official main and fork main matched at 73ecc5f2d4f1e9490bf8c35ca2f13c42a5fb3bcb. TCT-007 retains the shared-write slot and has an active branch; its local working changes cannot be observed. The feature branch was created from this immutable revision using the GitHub connector. Windows checkout and Git clone in the Linux container were unavailable (DNS failure); no shared primary checkout was changed.

- Registry v1: six reviewed skills, four typed configuration schemas, two capability-only previews, explicit source/model/policy/evidence requirements, trusted caps and availability reasons. Recorded-source ID, version and bounds reuse the accepted SourceRequest contract. Stored audit/contact targets resolve through the existing company read seam; no arbitrary URL or claim of verified identity. Proposed audit/contact cap 0–1 is draft-only, not an approved network budget.
- DraftRequest / PlanPreview v1: strict bounded envelope, field-level semantic errors, normalized effective inputs, applied defaults, stored target, source/provider intent, capability and policy decisions. Invalid effective plan is null. Preview is structurally read-only; all authorized external requests/model calls are zero and execution is always disabled. No run engine, migration, source execution, model inference or contact collection. Existing replay endpoint is unchanged.
- Feature-local router exposes GET /api/research-skills and POST /api/research-skills/preview; production middleware remains untouched. React launcher loads registry, configures fields, uses selected company context without replacing stored search, caches per-skill inputs, aborts and guards asynchronous previews, shows field errors, effective inputs and reasons, restores trigger focus on dismissal, and disables start. Comparison is not treated as a run. Responsive CSS uses existing VSPH tokens.
- TCT-011 handoff: src/vsph_leads/skill_draft/README.md and tests/features/skill-draft/fixtures/research-draft-v1.json (three complete representative request/response pairs). Future run service must revalidate trusted inputs/capabilities/policy on the server; a client preview cannot confer authority.

### Focused verification

Tested registry/API/contract code revision: 9cf4f2bcf4f89f1f34de376c337a58e179b2d6ed (feature-local subset). Linux Python 3.13.5, Pydantic 2.13.5, FastAPI 0.128.2, pytest 9.0.2; reconstructed the relevant recorded-source request contract, not the full repository or real storage. Before implementation the first test failed at import/collection because the module did not yet exist; this is not a full behavioral red-green cycle. Fresh focused commands:

- PYTHONPATH=src python -m pytest -q tests/features/skill-draft/test_skill_draft.py tests/features/skill-draft/test_skill_draft_api.py — PASS, 4 passed in 0.31 s. Domain + feature-only FastAPI router with controlled read-only company lookup, not production middleware or SQLite.
- tsc --target ES2022 --module commonjs --lib ES2022,DOM --strict --noUnusedLocals --noUnusedParameters --outDir api-build frontend/src/skill-draft/api.ts — PASS (global TS 5.8.3).
- SKILL_API_MODULE pointing at compiled api.js, node --test tests/features/skill-draft/contract.test.cjs — PASS, 4 passed, 0 failed, 0 skipped (Node v22.16.0). Registry validation, shared fixtures, stale/mismatched response rejection, zero-effect invariants, local session/preview endpoint and signal propagation. No React DOM interaction verified.
- python -m compileall -q src/vsph_leads/skill_draft tests/features/skill-draft — PASS for reconstructed local domain/router/focused test subset only.
- Git blob identity: registry.py 18aaa53e9fe0324f55ec6bca91c0005e59ada134, router.py 569e2cc75842c9a0de4af08066f22b6527ce7c01, api.ts 9d899a7c8d8ede253679fe0ed7a01b5ee6017cfb, test_skill_draft.py 7771877feeb9eed14e5b050c63e33f63a3f39e18, test_skill_draft_api.py 4b821db8ea331dc735873c643c856d6367f52754, contract.test.cjs d4c9e9357cd40cb8c6dc4a5c6cd3086a57341699, research-draft-v1.json 735e3178394f2c7abb4e371c6a1238605c80e754. Fixture parity checked via actual feature API and Node tests. Full Git working-tree diff check NOT RUN.

### Pending production integration and review

BLOCKED: shared app.py and Discover.tsx registration while TCT-007 retains the slot. The two minimal shared edits and handoff are described in the feature README. Do not merge this branch as if the launcher were already reachable. The same implementation PR must contain serialized integration after upstream sync. The production regression module tests Host/Origin/CSRF, actual stored-company reads, SQLite logical snapshots before/after preview, stale async response, switching, focus, narrow viewport and external-request exclusion; NOT RUN. It explicitly skips when the production router is not yet registered; browser also requires built frontend. Remove the temporary registration skip after integration.

NOT RUN/BLOCKED: full locked dependency installation, full TypeScript/React build, integrated API/SQLite/browser regressions, desktop/narrow screenshots, real visual/accessibility review, full app/M0 regression, Windows checks, independent human review, configured CI. No claim of actual UI acceptance or no persisted side effects at the production seam. No real data, live research, paid calls, deployments or outreach. No new run/campaign ID is generated by preview.

Skills actually read: vendored implement, tdd, interface-design, code-review and verification-before-completion entrypoints. Applied domain/API/client contract seams, VSPH tokens/native controls, scoped comparison and evidence-first handoff; independent sub-agent code review was not available. Complete START and selected ticket read; longer required specifications were fetched and targeted sections inspected, but not every line of the longer/truncated documents was independently reviewed. No skill installers/scripts executed. No automatic merge.

Next authorized action: coordinator release/serialize shared integration with TCT-007, synchronize base, register router and launcher, execute locked build and full verification in isolated checkout, inspect actual screenshots, update this same PR and obtain explicit TCT-008 acceptance. All acceptance boxes remain unchecked.

## Post-TCT-007 synchronization and Windows baseline — 2026-12-08

PR #19 (TCT-007) merged at `65d60feaaf68db0ed0e1765b12096a22a9c31ee6`; official and fork main matched. TCT-008 was synchronized by merge at `53afca4a7980c57e9c6a0f4bc2c91dc3c09441c5`, preserving all prior feature commits without force-push. Owner @ThunderKhan supplied a Windows PowerShell transcript from that exact synchronized revision, clean before installation, zero behind and seven ahead. This is owner-executed verification evidence, not agent-executed Windows testing.

- Python 3.12.10, locked uv installation of 30 packages: PASS (non-blocking hardlink fallback warning). npm ci, npm run typecheck and npm run build: PASS (37 modules, 730 ms). npm audit reported zero known vulnerabilities.
- Focused pytest: 4 passed in 2.28 s; included in the combined suite. Standalone strict TypeScript API client compilation succeeded; node --test tests/features/skill-draft/contract.test.cjs: 4 passed, zero failures/skips.
- uv run pytest --collect-only -q: 64 collected. uv run pytest -v --basetemp $testDir: 62 passed, two intentional TCT-008 registration skips, one existing Starlette/AnyIO deprecation warning, 29.38 s. This includes TCT-007 and existing browser regressions. 66 distinct passing application/Node tests; no claim of a fresh separate M0 probe suite. No integrated TCT-008 browser/API pass at this revision.
- Python compileall and git diff --check upstream/main...HEAD returned no errors. Generated profile/audit screenshots were listed, not visually reviewed. Installation generated untracked src/vsph_leads.egg-info/; do not commit it. No new ignore/manifests changes are needed for this ticket.

## Serialized production registration — 2026-12-08

With TCT-007 merged, integrate the two agreed shared seams in this same branch: app.py adds skill_draft_router before the static mount; Discover.tsx adds SkillLauncher between stored search and recorded discovery. Existing audit registration and middleware are unchanged. The registry now explicitly acknowledges the separate synthetic audit capability and denies draft-mediated execution; this is not a new audit implementation or a target-eligibility claim. The production regression asserts the router exists, uses a distinct loopback port 18770 (TCT-007 uses 18769), checks empty audit history after preview, and captures full-page desktop/narrow visual evidence. No shared migration, dependency, policy or predecessor edits.

Integrated locked build, production API and browser regression, screenshot visual review and combined suite at the new revision: NOT RUN. Repeat verification on Windows before acceptance; keep IN_REVIEW and all acceptance boxes unchecked. Earlier registration blocker is superseded by this integration. No automatic merge.

## Integrated Windows verification and CSP-safe test correction — 2026-12-08

Owner-supplied Windows transcript at `b30732a9f1a23c69a1f3fc9eeb3bda8f24efd45d`: npm typecheck and production build PASS (40 modules, 729 ms); production API PASS, including actual local company reads, CSRF/origin rejection and unchanged SQLite logical snapshot. Focused integration: 1 passed, 1 failed. Full suite: 63 passed, 1 failed, zero skips (33.08 s). Browser test successfully rendered valid and invalid previews, disabled start and captured desktop-plan.png, then failed at Playwright wait_for_function because strict CSP forbids string eval. Narrow screenshot and remaining stale-response/context assertions were not reached. Compileall and git diff --check succeeded. Manual link navigation from ChatGPT returned local_origin_required (403); server startup and seed import succeeded. Cross-site header is the likely cause, not the query parameter itself; direct address-bar navigation should be used. Added a cross-site navigation rejection regression and direct-navigation API allowance assertion. No production security policy changes.

Test-only correction: use a DOM hold marker plus Playwright locator assertion, buffer the real preview JSON before releasing the deliberately stale response, and allow the resulting microtasks/render to settle before checking that the stale plan is absent. Retain the strict CSP, real server, no-external-request and database invariants. Re-run corrected browser/API and full suite. The correction is not yet verified on Windows; ticket remains IN_REVIEW.

## Final integrated technical verification — 2026-12-08

Owner @ThunderKhan supplied the successful Windows PowerShell transcript at exact revision `c0f4717d6993d3ff7f689cb839e6c27dbd4935c5`, Python 3.12.10 / pytest 9.0.2. Fast-forward from b30732a succeeded. The preceding production build and Node contract results remain applicable to unchanged frontend production and contract code; the CSP correction modified only the integration test and this ticket.

- uv run pytest -v tests/features/skill-draft/test_skill_draft_integration.py --basetemp $testDir: **2 passed**, 1 warning, 5.43 s. The corrected stale-response browser test and production API/SQLite test both passed without weakening CSP.
- uv run pytest -q: **64 passed**, 0 failed, 0 skipped, 1 warning, 32.65 s. This includes both focused integration tests and all prior Python feature regressions. Earlier unchanged Node contract suite: 4 passed; 68 distinct passing tests across these suites, not counting repeated focused tests twice.
- git diff --check upstream/main...HEAD: PASS (no output). Both main branches independently verified at 65d60feaaf68db0ed0e1765b12096a22a9c31ee6. The Starlette/AnyIO BlockingPortal deprecation warning is non-blocking.
- Desktop and narrow screenshots produced: desktop-plan.png (203484 bytes), narrow-plan.png (183235 bytes). The transcript establishes creation, not visual inspection. Responsive width, focus, stale-preview isolation, stored context, local-only traffic, and database snapshot assertions passed. Screenshots have not been supplied for visual review; manual browser navigation after the prior cross-site rejection has not been independently confirmed.

Technical checks pass for the tested revision. The coordinator explicitly directed the ticket to be marked DONE on 2026-12-08; this is owner acceptance of the implementation and recorded verification. Visual inspection of screenshots was not independently performed, and no independent human review is claimed. These are disclosed limitations, not outstanding ticket blockers. The single implementation PR is still to be opened/merged by the owner (the earlier connector PR creation attempt returned HTTP 403). No automatic merge.

## Owner acceptance — 2026-12-08

Status: DONE. The owner accepted the ticket following 64 passing Python tests and four passing Node contract tests, with no failures or skips. Tested executable revision: `c0f4717d6993d3ff7f689cb839e6c27dbd4935c5`. The subsequent commits are documentation only. The remaining PR publication/merge is administrative; no additional implementation or verification blocker is imposed on successor tickets. The final PR-record checkbox reflects that PR publication is not yet verified, not a technical acceptance gate.
