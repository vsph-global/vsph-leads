# TCT-005 — Discover sourced businesses and persist unique identities

- Milestone: M1
- Track: Core
- Status: DONE
- Owner: @ThunderKhan
- Branch: `tct/TCT-005-source-discovery`
- Base: `6e6ddf9564998b6ded6f79f27324f691362cf753`
- Prerequisite: [TCT-003](TCT-003-seeded-discovery.md) — DONE; final closure reconciled in this PR.
- Suggested parallel partner: [TCT-006](TCT-006-company-profile.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

From approved source or recorded response through normalized candidate/identity persistence to searchable result cards and CLI. Retain unresolved status and provenance.

## Write boundary

- `src/vsph_leads/discovery/**`
- `frontend/src/discovery/**`
- `tests/features/discovery/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use the shared seed/identity contract; no other feature writes.

## Acceptance and verification

- [x] Source policy/preflight; quota/blocked/error/unknown; duplicate aliases no duplicate company; source and evidence refs; no invented target. Live permitted source validation only with explicit authorization; recorded transport tests independent.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [x] Record tested revision, commands/results, limitations and applicable human review; administrative acceptance reconciled in the TCT-007 implementation PR after PR #17 merged.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [07_DISCOVERY.md](../07_DISCOVERY.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

### Implementation candidate — 2026-12-08

Coordinator assigned this ticket and directed continuing from the merged synthetic foundation without reopening TCT-003. Scope maps proposed feature paths to existing discovery modules; necessary shared edits limited to `src/vsph_leads/db.py`, `src/vsph_leads/cli.py`, and additive `migrations/versions/0002_source_discovery.py`. No manifest, M0 probe, A2UI, profile-feature or upstream main changes in the implementation commit. Subsequent coordinator-authorized documentation-only reconciliation of TCT-003 is included in this same PR. Shared slot intent established by assignment; combined integration and exact-revision risk disposition pending.

- Recorded adapter: fixed fictional `synthetic_directory_v1` recordings and explicit confirmation; all other sources denied, zero request budget stops acquisition. Normalized query and optional city/industry; one recorded request, 1–20 candidates, bounded cursor. Statuses distinguish ok, empty, partial, blocked, quota_exhausted, policy_denied, error and unknown. Unknown query is not empty. Invalid source records rejected, unusable website hints retained as unknown with explicit invalid hint status. URLs restricted to synthetic HTTP(S) `.test`; no external calls. No live provider/license/coverage validation authorized.
- Persistence: single additive migration preserves `0001_seed`. Source-qualified record IDs distinct from stable company IDs. Explicit alias with corroborating location and website evidence can link to a stored record; names/domains alone never merge. Missing/conflicting alias target stays separate and ambiguous. Existing mapping is immutable; conflict requires future review, not automatic destructive merge. Immutable observations retain recorded timestamp, attribution, query, source ID, alias claim, resolution note and run reference. Retry of identical request/recording returns same run and IDs. SQLite BEGIN IMMEDIATE serializes identity writes and migration; commit is atomic. No live operator DB touched.
- Public interfaces: `POST /api/companies/discover`, `discover-recorded` CLI use same service. Legacy `IdentityRead`, `EvidenceRead` and seed response values unchanged; optional `CompanyRead.source_details` holds separate typed source observations and identity/website-resolution statuses (source-linked does not mean verified). Old seed fixture unchanged; representative sourced-company fixture at `tests/features/discovery/fixtures/recorded-company.json`. Consumers must inspect source_details to see recorded observations and ambiguity; seed evidence remains distinct. Discover keeps stored search separate from explicit synthetic replay, shows outcome, evidence count/attribution and uncertainty. TCT-006 owns contextual profile; no profile implementation added here.

### Verification evidence

Agent Linux reconstructed exact source subset from upstream (not full Git checkout; DNS blocked); Python 3.13.5 and relevant pinned runtime versions installed. Initial tracer test failed collection because source module did not exist, then passed. `PYTHONPATH=src python -m pytest tests -q`: 20 passed, 1 skipped (new browser test requires built frontend), 14.52s. Includes 4 original backend tests, 6 seed recovery regressions on new schema, 10 source-discovery tests: API/CLI retry, policy/bounds/statuses, corroborated alias and conflicts, missing/invalid hint, pagination/out-of-order alias, concurrent eight-worker replay, backup/restore, original-schema upgrade, transaction rollback and orphan FKs, representative read contract. `PYTHONPATH=src python -m compileall -q src migrations tests`: PASS. Global TypeScript 5.8.3 `tsc --noEmit --strict --target es2022 --lib es2022,dom src/discovery/api.ts`: PASS (API module only). New source UI browser test written, NOT RUN; original browser test not reconstructed. No full frontend typecheck/build, browser, new Windows tests or M0 rerun claimed. Earlier owner Windows transcript verified locked setup, Vite build/typecheck and 5/5 original application tests at base. User reported standalone prerequisite test path missing; six equivalent recovery tests now included in this slice. No configured CI/lint claims. Skills read: implement, tdd, database-migration, verification-before-completion; self-review only. No independent human review or blanket risk acceptance claimed. Remaining full-checkout and human acceptance required; acceptance boxes stay open pending evidence.

### Windows verification and demonstration (isolated worktree)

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
```

Only use a new temporary database for demo:

```powershell
$env:VSPH_LEADS_DB = Join-Path $env:TEMP ("vsph-recorded-" + [guid]::NewGuid() + ".sqlite3")
uv run vsph-leads init
uv run vsph-leads import-seed tests/contracts/seed.json
uv run vsph-leads discover-recorded forge --confirm
uv run vsph-leads discover-recorded forge --confirm
uv run vsph-leads search forge
uv run vsph-leads discover-recorded "forge refresh" --confirm
uv run vsph-leads serve
```

Type `http://127.0.0.1:8765/` directly in a new browser tab (do not follow an external link), search `forge`, run recorded `blocked`, `partial` and `missing website`; stored records remain searchable. No operator migration, live discovery or outreach. Review exact diff, combined upstream and shared-contract compatibility; do not mark DONE or merge before technical verification and human risk disposition.

## Windows verification and final agent review — 2026-12-08

Tested implementation: `f2d5957967a61ab3ab24a4eb2abcdf3112079600`; owner-provided Windows PowerShell transcript from the isolated TCT-005 worktree. This is reviewed terminal evidence, not an independent Windows execution by the agent. The follow-up is documentation-only.

- `uv sync --locked --extra test`: PASS, 30 packages checked. `npm ci`: PASS, 21 packages added, 0 vulnerabilities reported; `npm run typecheck`: PASS; `npm run build`: PASS, Vite 6.4.6, 31 modules, 747 ms, JS 199.27 kB / gzip 62.64 kB.
- `uv run pytest -q`: **22 passed, 0 skipped, 26.95 s**, one Starlette/AnyIO deprecation warning. Both real loopback Playwright suites passed. Covers source outcome states, policy, normalization, replay, conservative alias/conflict handling, legacy seed DTO, migration, rollback, FK rejection, concurrent ingestion, restore, restart, responsive and keyboard behavior and no external browser requests in tested flows.
- `uv run python -m compileall -q src migrations tests`: PASS. `git diff --check upstream/main...HEAD`: PASS. Only generated `src/vsph_leads.egg-info/` reported untracked; do not commit it.
- M0 regressions: `uv run python -B -m unittest discover -s tests -v` in `spikes/m0/integration` 10/10 (0.002 s), `runtime` 15/15 (5.121 s), `website` 20/20 (0.369 s), `contacts` 25/25 (1.158 s). `uv run python -B -m pytest spikes/m0/discovery/tests -q`: 20/20 (0.14 s). **112/112 across six suites**, zero failures or skips.
- Isolated demo: `uv run vsph-leads init`, `uv run vsph-leads discover-recorded forge --confirm`, `uv run vsph-leads search forge` and `uv run vsph-leads serve` succeeded. Three source records produced two distinct companies; source-qualified alias and separate same-name/shared-domain company observed in actual CLI output. Uvicorn started and stopped cleanly. External-link navigation `GET /?utm_source=chatgpt.com` returned 403; likely existing cross-site request protection, exact headers not captured. Direct manual navigation retry NOT RUN in supplied log; automated same-origin browser tests PASS. Favicon 404 cosmetic. Do not weaken local security controls.

### Agent code review and integration limits

Reviewed exact published source adapter, validation, service, persistence/migration, API/CLI, frontend and regression test code. No blocking defect identified for the bounded synthetic tracer bullet. Policy denial and zero budget exit without acquisition; no external transport; stable source-record key and serialized write transaction preserve identity and retry semantics; source errors are not interpreted as empty. The existing seed fixture remains unchanged. Migration adds tables/indexes without rewriting 0001; destructive downgrade refused; use reviewed backup. Deliberately unresolved alias seen before its target stays distinct even if target later appears; existing identities are not automatically merged. Legacy website field retains original hint, so consumers must read `source_details.website_resolution` and observation history for conflicting or newer hints. Search matches stored company fields, not all historical alias names; no real-world resolution or coverage claim. These limitations are bounded to the synthetic slice and not evidence of production readiness.

At review, upstream remained `6e6ddf9564998b6ded6f79f27324f691362cf753`; TCT-005 was one commit ahead/zero behind. TCT-006 branch had seven changed paths, none overlapping the 15 implementation paths; its profile reader accepts existing seed-compatible fields but does not validate/display `source_details`. Coordinate its consumption of the representative fixture and combined integration test before claiming sourced profile completeness. No TCT-006 code modified. No configured CI/lint/Python static type pass claimed. Human risk review or exact-revision narrow coordinator acceptance for TCT-005 remains pending; keep IN_REVIEW, no automatic merge. Coordinator expressly authorized reconciliation of TCT-003 ticket closure as the sole extra documentation path in this PR. Prior pending Windows statements above are historical and superseded by this evidence.

## Coordinator acceptance and closure — 2026-12-08

The human coordinator explicitly accepted the merged synthetic source-discovery and identity-resolution implementation in [PR #17](https://github.com/vsph-global/vsph-leads/pull/17), merged at `677960d53ca3a9c547b49e0cd874a5a41eadfd24`, including the recorded verification and residual limitations above. This constitutes the scoped coordinator risk disposition for TCT-005, not an independently submitted peer review. The historical owner-provided Windows evidence at tested implementation `f2d5957967a61ab3ab24a4eb2abcdf3112079600` records 22 application tests and 90 M0 regressions passed (112/112 across six suites), locked setup, frontend typecheck/build and compile checks. These are historical results, not fresh TCT-007 runs. The coordinator also confirms TCT-006 merged and accepted through PR #18. Earlier pending acceptance, combined integration and IN_REVIEW instructions in this record are superseded for TCT-005 closure; the original test results and technical limitations remain preserved. Live source coverage, official-domain verification and production readiness remain unestablished. This administrative reconciliation is included in the necessary TCT-007 implementation PR, not a separate closure PR.
