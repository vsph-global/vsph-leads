# TCT-007 — Run bounded HTTP screening and inspect evidence

- Milestone: M2
- Track: Core
- Status: DONE
- Owner: @ThunderKhan
- Branch: `tct/TCT-007-http-audit`
- Base: `73ecc5f2d4f1e9490bf8c35ca2f13c42a5fb3bcb`
- Prerequisites: [TCT-005](TCT-005-source-discovery.md), [TCT-006](TCT-006-company-profile.md) — merged and explicitly accepted by coordinator; TCT-005 administrative reconciliation included here.
- Suggested parallel partner: [TCT-008](TCT-008-skill-draft.md)
- Shared-file writer: Coordinator assigned shared-write slot; TCT-008 feature remains out of scope.

## Outcome

Audit one resolved company using HTTP-first policy and deterministic checks, persist observations and view in contextual audit/evidence detail via API/CLI.

## Write boundary

- `src/vsph_leads/http_audit/**` (actual flat layout)
- `frontend/src/http-audit/**` (actual flat layout)
- `tests/features/http-audit/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Own network/evidence seam and audit feature, publish accepted read/write interfaces for later browser and contact adapters. No uncontrolled live calls.

## Acceptance and verification

- [x] Controlled synthetic transport checks URL/simulated DNS/peer/redirect, limits, recorded robots/policy, statuses; evidence timestamp and coverage; blocked != broken; no raw HTML; negative network tripwires. Live transport and production egress validation remain outside the accepted synthetic scope.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and scoped coordinator disposition in this ticket for inclusion in the single implementation PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [08_WEBSITE_AUDIT.md](../08_WEBSITE_AUDIT.md), [12_SECURITY.md](../12_SECURITY.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

### Implementation candidate — 2026-12-08

Coordinator authorized implementation and scoped TCT-005 closure, not live acquisition or merge. Both remote main branches verified identical at base; no open upstream PR returned at orientation. Isolated remote branch; no access to local Windows checkout, direct Git DNS blocked. Shared edits: app/router registration, CLI, schema revision, one successor migration, existing CompanyProfile tab, and one legacy seed-recovery assertion for the expected new migration head. No TCT-008 implementation or ticket, manifests, historical migrations, shared tracker or STATE edits.

- Eligibility uses CompanyRead/source_details and all observed and legacy hints. Missing, conflicting, ambiguous, policy-denied and unverified candidates remain distinct. Only the exact fictional Aster seed/evidence association is approved for synthetic replay; it does not promote company or official domain verification. No arbitrary URL input or live crawler.
- Offline bounded HTTP replay validates scheme, default port, credentials, canonical authority, public simulated DNS addresses, matching simulated connected peer and same-origin allowed paths on redirects; no actual socket or DNS adapter. Explicit recorded source/robots permission flags, sequential per-run requests, three redirects, 0–12 requests (8 default), 32 KiB response and 128 KiB aggregate cap, simulated 1 s/5 s time caps, compressed bodies refused, static HTML parsing only for eligible content. No retries, no remote access, no live TLS or DNS pinning claim.
- Version http-v1 catalog records A-01, A-03, A-04, A-05, A-07 and A-10 supported static observations; A-06 static viewport note does not measure browser overflow. A-02, A-08/09, A-11/12/13 not measured; A-14 not applicable to the approved fixture. Blocked/unknown/error/not_run do not establish website defect. Coverage counts distinct measured checks; no health or opportunity score.
- Additive `0003_http_audit`: immutable audit metadata plus ordered company-scoped observations with composite FK, atomic transaction, request-ID idempotency and history. No raw HTML, screenshots or artifact files. UTC replay capture time, policy/catalog/check versions, stable audit/evidence IDs, bounded excerpts, source URL, coverage and limitations. Prior migrations unchanged. No destructive downgrade; restore reviewed backup.
- Public seam for later TCT-009/TCT-014: `AuditRequest`, `AuditRead`, `ObservationRead`, `AuditService.run/history/get_evidence`; typed company-scoped retrieval and bounded HTTP-specific write. Later browser/contact writers need their own exercised typed extensions and policy enforcement, not arbitrary insertion into HTTP records. API GET/POST /api/companies/{company_id}/audits; GET /api/companies/{company_id}/audits/{audit_id}/evidence/{evidence_id}; CLI audit-recorded, audit-history, audit-evidence. Existing loopback Host/Origin/CSRF middleware retained. Profile Audit tab reads history only unless explicitly confirmed synthetic replay; text-only evidence, no active website content.

### Initial implementation verification and limitations (historical)

- PASS: reconstructed three exact candidate blobs in Linux, checked their Git blob SHA: checks.py `8161d5bfe0a7fc12279d5d4d695c6efd8407b07d`, transport.py `33d5284fae82378fe5b2e7064351390f5975b7db`, test_http_audit_transport.py `68c9ac7df07cac985f618df3a76bdb27fd8a3dce`. `PYTHONPATH=src python -m pytest -q tests/features/http-audit/test_http_audit_transport.py`: 30 passed, 0.09s (Python 3.13.5). Includes simulated egress controls, bounds, malicious HTML, blocked/unknown semantics and socket/DNS tripwires. Direct healthy replay: three requests, 15 observations, six distinct measured checks.
- NOT RUN: service/API/CLI/migration/backup-restore integration tests and contextual Playwright test authored but not executed here; full application and M0 regression suites, frontend build/typecheck, full compile, CI/lint and Windows verification not run. Full checkout blocked by DNS. The 30 tests are fresh core-only evidence, not proof of complete vertical-slice acceptance. The service integration test expected coverage was corrected to six based on direct core output; integration assertion remains unexecuted.
- Actual live egress, real DNS, TLS, robots retrieval/parser and browser checks NOT RUN and disabled/not implemented by design. Offline replay limits do not establish production network security. No cross-run global scheduler/concurrency; no real prospect collection, external website requests or paid calls. Human review and technical integration verification remain pending. Standards/spec self-review only; no independent peer review or full security certification. Skills consulted: implement, tdd, security-threat-model, database-migration, code-review and verification-before-completion (no spawned parallel review agents). Full mandated documentation review not claimed where connector output truncated.
- At initial handoff, acceptance boxes remained open pending Windows evidence and coordinator disposition. Superseded for the synthetic slice by the closure record below. No automatic merge.

### Windows verification and demonstration

```powershell
uv sync --locked --extra test
Push-Location frontend
npm ci
npm run typecheck
npm run build
Pop-Location
uv run playwright install chromium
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

Use only a new temporary database:

```powershell
$env:VSPH_LEADS_DB = Join-Path $env:TEMP ("vsph-http-audit-" + [guid]::NewGuid() + ".sqlite3")
uv run vsph-leads init
uv run vsph-leads import-seed tests/contracts/seed.json
$company = "8cfa50e0-19b8-518d-90f4-930801a7d103"
uv run vsph-leads audit-recorded $company --confirm --request-id example-1
uv run vsph-leads audit-recorded $company --confirm --request-id example-1
uv run vsph-leads audit-history $company
uv run vsph-leads serve
```

Manually navigate to http://127.0.0.1:8765/, select Aster Forge, open Audit, inspect stored evidence, explicitly confirm another fixture replay and verify history. Never use operator database or real websites. The original handoff requested human review before closure; see the scoped coordinator disposition below. Manual UI inspection is recommended but is not claimed as completed.

### Windows verification and coordinator closure — 2026-12-08

Owner-provided Windows PowerShell transcript verifies exact implementation revision `158ac815f11a249e8797c53fa0a275a2166a0f2a` on `tct/TCT-007-http-audit` (Python 3.12.10). Remote comparison at review confirmed one implementation commit ahead and zero behind upstream `main` at `73ecc5f2d4f1e9490bf8c35ca2f13c42a5fb3bcb`, with 19 changed paths matching the documented boundary, including the authorized TCT-005 reconciliation.

- PASS: `uv sync --locked --extra test`, frontend `npm ci`, `npm run typecheck`, `npm run build`, Chromium installation, `uv run pytest tests/features/http-audit -v` (33 passed), `uv run pytest -q` (58 passed, including contextual Playwright and service/API/CLI/migration/backup-restore coverage), `uv run python -m compileall -q src migrations tests`, and `git diff --check upstream/main...HEAD`.
- PASS: M0 unittest regressions (integration 10, runtime 15, website 20, contacts 25) and discovery pytest regressions (20). Total: 148 tests across full application and M0 suites; 181 successful executions including the repeated focused suite. Starlette/AnyIO deprecation and uv hardlink fallback warnings were non-blocking.
- PASS: temporary database initialization, fictional seed import, initial empty audit history, healthy replay (completed, 3/8 requests, 6/14 measured checks), repeated request-ID idempotency, broken replay (partial, 2/8 requests, 5/14 measured checks), missing metadata/noindex/recorded HTTP 404 findings and history containing exactly two audits. Local server and frontend assets returned HTTP 200. No manual Audit-tab inspection is evidenced; the automated contextual Playwright test passed. No remote CI, independent peer review, live DNS/TLS/robots retrieval or production egress validation is claimed.

The human coordinator explicitly requested TCT-007 be marked DONE after reviewing the supplied Windows verification, for the bounded synthetic implementation, before opening its single upstream PR. This is a scoped coordinator disposition, not independent peer review or production security certification. The initial pending integration/Windows verification and acceptance status are superseded by the results and disposition above; residual synthetic-only limitations remain in force. No real website acquisition, scoring or lead qualification is authorized. Subsequent tickets may proceed on the accepted synthetic interface once the implementation is integrated; no stale IN_REVIEW status blocks them. DONE records accepted ticket scope, not an assertion that the PR has already merged. Merge remains a separate coordinator action.
