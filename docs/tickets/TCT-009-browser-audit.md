# TCT-009 — Inspect sampled desktop and mobile website evidence

- Milestone: M2
- Track: Core
- Status: IN_REVIEW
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

- [ ] Bound pages, time, resources, public-only egress including subresources, safe artifact paths; missing/blocked/untested explicit; test screenshot and cleanup, no intrusive scans.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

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
