# TCT-009 — Inspect sampled desktop and mobile website evidence

- Milestone: M2
- Track: Core
- Status: DONE (on merge)
- Implementation PR: [#21](https://github.com/vsph-global/vsph-leads/pull/21)
- Owner: @ThunderKhan
- Blocked by: [TCT-007](TCT-007-http-audit.md)
- Suggested parallel partner: [TCT-010](TCT-010-provider-settings.md)
- Shared-file writer: Coordinator assigned TCT-009 the shared-write slot; TCT-010 feature modules untouched.
- Branch: `tct/TCT-009-browser-audit`
- Base: `3dbff55a4e9088aaed75200398c00d97659af190` (fork and upstream main verified at start).

## Outcome

Select deeper audit for a company, use controlled browser fixtures, persist measurements and safe screenshot artifacts; inspect viewport/timestamp/coverage.

## Write boundary

- `src/vsph_leads/browser_audit/**`
- `frontend/src/browser-audit/**`
- `tests/features/browser-audit/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths mapped to the existing flat feature organization. Shared edits: app/router registration, CLI, database schema marker, additive `0004_browser_audit` migration, contextual `frontend/src/http-audit/AuditSection.tsx` integration, and two existing migration revision assertions. No unrelated scaffolding or cross-feature rewrites. Use HTTP/evidence contract; add approved dependency through shared-writer window if necessary; no full Lighthouse guarantee.

## Acceptance and verification

- [x] Bound pages, time, resources, deny external network transport for the controlled synthetic fixtures (including subresources), safe artifact paths; missing/blocked/untested explicit; test screenshot and cleanup, no intrusive scans. Accepted synthetic scope only: live public-only egress enforcement remains unverified and live browser mode disabled.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single implementation [PR #21](https://github.com/vsph-global/vsph-leads/pull/21).

Read [workflow](README.md), [parallel rules](PARALLEL.md), [08_WEBSITE_AUDIT.md](../08_WEBSITE_AUDIT.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

### Implementation and evidence (2026-12-08)

- Passing TCT-007 A-01 evidence is a prerequisite; exact fictional Aster Forge eligibility reused. Browser request requires confirmation and stable request ID. HTTP-v1 contracts/history retained; separate browser-v1 evidence and offline-fixture-v1 policy.
- Actual Chromium in-memory fixture rendering, fresh desktop/mobile contexts, sandbox enabled, offline mode, deny-all HTTP routes, host resolver rejection, restricted CSP, service workers blocked, WebSocket route interception and downloads disabled. No actual URL navigation or network fetch; source URLs are fixture references. Sampled links render fixed documents; unavailable destinations are recorded 403/404 scenarios, not measured network responses. No arbitrary HTML or target URLs supplied by callers. Managed Chromium policy in the Linux probe rejected fictional-origin navigation; in-memory rendering chosen without weakening policy.
- 1366 x 768 desktop and 390 x 844 mobile emulation, scale 1, locale en-US, UTC, no persistent profile. A-06 overflow, A-07 sampled destinations, A-10 visible contact path; A-08 resource entries and synthetic elapsed time with unknown performance verdict; A-09 not_run. No real-user, physical-device, accessibility certification, health score or qualification claims.
- Worker wall deadline 45 seconds, 5-second Playwright operation timeouts, at most two sampled destinations per viewport, one page per context, post-capture 16 intercepted-request count limit; fixed content only. Process group or scoped Windows taskkill cleanup. Heavy audit process/workspace lock. No durable worker scheduling.
- Managed PNG-only artifacts under DB sibling <db-name>.browser-artifacts; 2 MiB per screenshot, 64 MiB workspace quota, generated UUID names, scoped retrieval, size/hash checks, symlink/reparse rejection, exclusive temp creation, atomic rename, orphan reconciliation under database transaction. Restore requires SQLite backup plus artifact directory. No raw HTML served. Not a filesystem security boundary against a hostile local administrator.
- Additive migration 0004_browser_audit preserves prior migrations and records parent HTTP association, company-scoped audit/captures and evidence; no operator DB touched. No manifest change: use existing locked Playwright 1.57.0 test extra and Chromium installation; unavailable browser yields explicit error audit.
- API and CLI use shared service; existing application security middleware retained. Existing company-profile Audit tab exposes browser history, explicit deeper audit and managed screenshot previews. No TCT-010 edits, live crawling or merge.

### Verification evidence

PASS (isolated Linux exact blob tests, not full repository checkout): Playwright 1.57.0, system Chromium 144.0.7559.96 sandbox enabled. Capture blob 71f0ddf985ead3844ed59b3208f35d3703c5eb8c and capture test blob 8684404a9f50070e1bd19c474a47309ab10d7660: 14 passed in 7.55s. Worker blob 185c65d7785d3cd85af0d3b7aef73372b93145c8 and worker test blob f2398a8b75089c378ff7b1e2892b70a24a6c023b: 2 passed in 3.84s (actual screenshots, early forced timeout, subsequent successful run). Loopback tripwire observed no connections for static hostile image/iframe and link fixture. Seven scenarios rendered with real screenshots; healthy mobile width 390, overflowing width 924, intentional scroll fixture width 390. Dynamic contact link detected. Healthy probe wall 2.25 s, sampled peak summed process-tree RSS 603.1 MiB (shared pages can be double-counted), desktop PNG 19,461 B, mobile PNG 16,795 B. Measurements exclude complete application.

FAIL during exploration: active nonced malicious WebSocket attempt hung in route interception. Final fixture uses unapproved script blocked by CSP; final focused tests passed. Independently verifying active WebSocket interception and complete network isolation remains outstanding. Early deadline/recovery test is not proof of killing a hung Chromium process tree.

NOT RUN: full application and M0 regressions, service/API/CLI integration, migration/backup/restore, artifact unit tests, contextual UI desktop/narrow verification, full frontend locked build/typecheck, Windows sandbox/process cleanup. Tests authored for these seams; direct Git clone unavailable due environment DNS, no local Windows access. No independent reviewer or human acceptance. Required documents fetched/read in part; some long connector responses were truncated, so full required reading not attested.

BLOCKED by design: live browser mode and real public-only egress verification. Offline fixture controls do not establish production security. No real prospect or external website requests authorized.

Remote scope check: 23 changed paths, five candidate commits, zero commits behind synchronized upstream and fork main at 3dbff55a4e9088aaed75200398c00d97659af190 before this documentation-only correction. No TCT-010 paths changed. This is a changed-path review, not a fresh full integration test.

### Review handoff

Run from isolated worktree against temporary databases:

```powershell
uv sync --locked --extra test
uv run playwright install chromium
Push-Location frontend
npm ci
npm run typecheck
npm run build
Pop-Location
uv run pytest tests/features/browser-audit -v
uv run pytest -q
uv run python -m compileall -q src migrations tests
git diff --check upstream/main...HEAD
foreach ($suite in @("integration","runtime","website","contacts")) {
    Push-Location "spikes/m0/$suite"
    uv run python -B -m unittest discover -s tests -v
    Pop-Location
}
uv run python -B -m pytest spikes/m0/discovery/tests -q
```

Skills consulted: repository implement, tdd, playwright, verification-before-completion, security-threat-model, code-review, database-migration. No independent review simulated. Acceptance boxes remain unchecked pending integrated verification and human review. Keep IN_REVIEW; do not merge automatically.


### Windows functional verification — 2026-12-08

Owner-provided PowerShell transcript at exact revision `0bfddf03f721d7c45bc4f34b680cdfa12f1293ff`, Python 3.12.10, Playwright 1.57.0, Chromium 143.0.7499.4: locked dependency sync and Chromium install, npm ci/typecheck/build, focused 20 passed / 1 skipped (29.16 s), full app 84 passed / 1 skipped (53.89 s), compilation and diff --check all passed. M0 integration 10, runtime 15, website 20, contacts 25, discovery 20 passed. 174 successful tests excluding repeated focused suite, zero failures, one skipped symlink test (host privilege). Includes API/CLI/persistence/migration/restore/transaction and actual contextual UI tests. Temporary database demo: three completed browser audits, six PNGs (105,157 bytes total); mobile healthy 390/390, overflow 924/390 (534 px), scrollable 390/390 with one internal scroll container. Audit service durations 1.140, 1.064, 1.247 s. User confirmed direct localhost access after a cross-site navigation 403; manual full-page screenshot shows all three records and six previews. Individual small-print fields not independently legible in screenshot; automated tests and terminal data support measurements. No middleware change or independent human security acceptance.

### Narrow security follow-up (candidate)

- Reproduced synchronous WebSocket route close hang in sandboxed Chromium 144.0.7559.96 / Playwright 1.57.0 Linux. Changed guard to intercept without connect_to_server or message forwarding; Playwright may simulate a client-side open, but no upstream socket is created. Existing fixture CSP connect-src none still applies; offline context and other restrictions retained. New active test omits CSP only in the controlled test context, uses a test-owned loopback listener, verifies actual WebSocket and HTTP fetch interception and zero accepted connections. PASS in isolated Linux probe (1.11 s).
- Managed storage now rejects multiple hard links as well as symlinks/reparse points, and only unlinks a temporary file after its own exclusive creation succeeds. Three real filesystem probe tests passed (0.04 s); metadata-only equivalent model used for isolated artifact probe, not full application integration. Root alias test uses Windows directory junction instead of symlink on Windows. Windows execution pending.
- Genuine renderer timeout test launches sandbox-enabled Chromium, samples browser/renderer PIDs via CDP, enters a finite 30 s JS busy loop, applies 12 s worker deadline and checks sampled processes are no longer executing. PASS in isolated Linux probe (12.15 s); worker termination strategy unchanged, test command seam extracted. The probe used minimal capture import stubs; real subprocess and Chromium behavior exercised. Linux zombies counted as stopped, not proof of reaping. Chromium launches a separate process group, so this is not proof of general descendant containment. Windows taskkill and sampled process checks pending. No global browser kill.
- Five new focused tests passed in isolated Linux probes; full checkout still blocked by DNS. New integration/full regressions NOT RUN at follow-up revision. Original Windows results apply to prior revision only. Live network mode remains disabled; no OS-level egress proof, adversarial local filesystem race guarantee, independent security review or merge acceptance. Ticket remains IN_REVIEW.
- Verification at new revision: rerun locked environment commands above; run `uv run pytest tests/features/browser-audit/test_browser_network_guards.py tests/features/browser-audit/test_browser_filesystem_guards.py tests/features/browser-audit/test_browser_hung_process.py -v` then focused/full app and M0 suites. Do not change Windows privileges to force a symlink test; report any skip and verify junction test. No TCT-010 changes.


### Windows security follow-up verification — 2026-12-08

Owner-provided PowerShell transcript at exact code revision `a4f6401978c6aad716013a552cdaaabbc1eccc5e` on `tct/TCT-009-browser-audit` (Windows, Python 3.12.10, pytest 9.0.2):

- PASS: targeted three security modules, 5 passed in 13.52 s: active WebSocket/HTTP interception, hard-link rejection, failed exclusive creation preserving existing temp, actual Windows managed-root junction rejection, and sampled Chromium process termination after deliberate renderer hang.
- PASS: `uv run pytest tests/features/browser-audit -v` — 25 passed, 1 skipped, 1 warning in 34.79 s; `uv run pytest -q` — 89 passed, 1 skipped, 1 warning in 73.76 s. Includes prior HTTP compatibility, migration, persistence, backup/restore, API/CLI, artifact and contextual UI integration tests. Symlink creation test remains skipped due host privileges; junction and hard-link cases passed, but do not substitute for actual file-symlink test. Starlette/AnyIO deprecation warning nonblocking.
- PASS: `uv run python -m compileall -q src migrations tests`, `git diff --check upstream/main...HEAD`; canonical M0 unittest suites integration 10, runtime 15, website 20, contacts 25, and discovery pytest 20 passed. Total 179 passing tests excluding repeated focused/security runs, 209 passing executions including repeats, no test failures; one unique skipped test. Prior locked installation/build/typecheck evidence at 0bfddf0 remains applicable to unchanged manifests/frontend; not rerun in this transcript. Generated untracked egg-info metadata excluded from changes.
- Remote comparison verified seven implementation/follow-up commits ahead, zero behind upstream main at `3dbff55a4e9088aaed75200398c00d97659af190`, 27 changed files within designated feature/shared-write scope, no TCT-010 paths. This evidence-only update does not change tested code.
- Supersedes prior Windows and integration NOT RUN entries, and the specific active WebSocket interception and sampled hung-renderer termination gaps for the tested fixtures. No universal descendant containment, production public-only egress enforcement, live network acquisition, independent human review or adversarial filesystem-race guarantee. Synthetic-only scope unchanged. The remaining security acceptance checkbox includes production egress wording, which is not proven and must be explicitly scoped by the human reviewer. No blanket approval inferred from the test transcript or manual UI confirmation.
- Review disposition: IN_REVIEW, awaiting distinct human review or exact-revision documented narrow risk acceptance under ENGINEERING.md and ticket workflow. Draft upstream PR attempts returned 403 connector permission restriction; maintainer must publish the single implementation PR. No merge or successor ticket authorized.


### Final scoped coordinator acceptance — 2026-12-08

@ThunderKhan explicitly accepted the tested implementation revision `a4f6401978c6aad716013a552cdaaabbc1eccc5e` for the controlled synthetic browser-audit scope, including the documented residual limitations, and requested DONE (on merge) and preparation of the final single implementation PR, with no automatic merge. This is exact-revision documented narrow risk acceptance under ENGINEERING.md and docs/tickets/README.md, not independent human security certification.

- Accepted evidence: 179 passing application/M0 tests (209 passing executions including repeated focused suites), no failures, one skipped actual Windows file-symlink test; five additional Windows security tests passed. Prior locked dependency, frontend typecheck/build and manual visual verification apply to unchanged frontend/manifests. Tested migration, backup/restore, persistence, scoped API/CLI, contextual UI, actual screenshots and measurements, active synthetic HTTP/WebSocket interception, hard-link/Windows junction rejection and sampled hung Chromium process termination.
- Accepted limitations: no live browsing or production public-only egress certification; live browser mode remains disabled. Actual Windows file-symlink rejection test skipped for host privilege; successful junction/hard-link tests are complementary. Sampled process termination is not universal descendant containment; filesystem checks do not establish protection against adversarial local races or a hostile administrator. No claim of independent review, physical-device testing, accessibility certification or complete real-user performance evaluation. No requirement for live/paid external requests is waived.
- Supersedes historical pending acceptance and follow-up verification dispositions above. Technical implementation is accepted only for this bounded synthetic scope; production/live acquisition remains a separate gated concern. No code or dependency changes since the tested revision; evidence and acceptance records only. No further implementation or successor ticket authorized by this acceptance.
- Ticket status DONE (on merge) is prospective until the human maintainer merges the single implementation PR into upstream main. PR publication is still an administrative action if the connector cannot create it. No merge authorized.

### PR publication — 2026-12-08

The coordinator opened [PR #21](https://github.com/vsph-global/vsph-leads/pull/21). Verified the open PR targets the official repository and contains the accepted revision, verification results, residual limitations and scoped human acceptance. This supersedes the earlier PR-publication blocker. All acceptance checkboxes are complete for the explicitly accepted synthetic scope. Status remains DONE (on merge) until the human-controlled upstream merge; no merge performed. This update changes only the ticket record.
