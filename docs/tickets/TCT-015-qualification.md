# TCT-015 — Produce evidence-backed opportunity ranking

- Milestone: M4
- Track: Core
- Status: DONE (implementation integrated in PR #27; owner-directed closure recorded in TCT-018)
- Owner: @ThunderKhan
- Blocked by: [TCT-013](TCT-013-adaptive-research.md), [TCT-014](TCT-014-contact-research.md)
- Suggested parallel partner: [TCT-016](TCT-016-overview.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Apply versioned deterministic qualification and score interval to supported findings, persist opportunity and expose ranked cards with separate health, confidence, intent and review state.

## Write boundary

- `src/vsph_leads/qualification/**`
- `frontend/src/qualification/**`
- `tests/features/qualification/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use provisional approved-for-test rubric, no claims of calibration; freeze rules/version and publish opportunity read DTO.

## Acceptance and verification

- [ ] Eligibility gates, missing/contradictory evidence, unknown bounds and conservative rank, reproducible rubric, no sale probability, contact absence alone not rejection; reviewed sample and negative tests.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [11_EVALUATION.md](../11_EVALUATION.md), [03_PRD.md](../03_PRD.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff — 2026-12-08

- Branch: `tct/TCT-015-qualification`; base: `2f6acb01d9bcf6633b4ca7ce68dade0a26f159a4`.
- Draft vertical slice: authoritative predecessor reads; fixture-only identity and evidence gates; provisional service mapping, fixed-denominator score interval, conservative ranking; immutable SQLite assessments; canonical opportunity DTO; local API/CLI; Discover and company profile integration.
- Shared write paths: app.py, db.py, cli.py, new 0007 migration, Discover.tsx and CompanyProfile.tsx. TCT-016's inspected remote branch was feature-local and its ticket specifies serialized shared integration. No TCT-016 files modified; teammate's uncommitted work and direct acknowledgement are unavailable.
- Actual isolated scratch verification: Python 3.13.5, pytest 9.0.2, `PYTHONPATH=src pytest -q tests/features/qualification/test_qualification_scoring.py`: initial missing-module collection failure, followed by 19 passing cases. Scoring and test Git blob hashes match remote. This was not a full repository checkout.
- Migration-backed integration cases authored, not executed: public API, identity, missing/cross-company evidence, blocked/healthy/finding audit, artifact integrity, persisted rank and history, contact uncertainty, migration, restart, rollback, concurrent idempotency and backup/restore.
- See [qualification README](../../src/vsph_leads/qualification/README.md) for contract, provisional rubric, expected synthetic examples and Windows verification. Examples are expected outcomes, not observed end-to-end output or human-reviewed calibration.
- Direct Git clone/archive unavailable in execution environment; locked dependency install, actual migration, full pytest, typecheck, build, browser checks, visual screenshots and independent human review remain pending. START and ticket/parallel rules read; qualification requirements and predecessor contract excerpts inspected; full required document/source review incomplete.
- No external research, inference, outreach, paid calls, production changes or operator data. No PR opened or merge performed.
- **Do not merge or unblock dependent tickets before technical verification and owner acceptance.** TCT-016 remains independently eligible.

### Windows verification and regression correction — 2026-12-08

- Owner-supplied Windows PowerShell output for `1857b6d762ded18f13b432769b0ffff72312255b`: locked Python dependencies, Chromium installation, npm ci, 19 scoring tests, TypeScript typecheck, Vite build, and 4 qualification integration tests passed. Full `uv run pytest -q`: 226 passed, 7 failed, 1 skipped, 1 dependency deprecation warning in 128.14 s. Final Git diff checks not reached.
- Seven failures were stale `0006_contact_research` assertions after successful upgrade to `0007_qualification`. Correction within this ticket's designated shared-write slot: `tests/features/discovery/test_seed_recovery.py` and `tests/features/http-audit/test_http_audit_service.py` use the application `REVISION` constant for current-schema checks, preserving historical migration targets and all integrity/recovery assertions. Inspected TCT-016 remote head `7cf158df84756804fe1154a5999830c4b2a11c47`; no overlapping changed paths. Local uncommitted work and direct teammate acknowledgement remain unavailable.
- Correction not yet executed on Windows; rerun both affected modules and full suite, then Git diff checks. Visual verification and independent review still pending; remain IN_REVIEW.

### Final automated verification — 2026-12-08

- Owner-supplied Windows PowerShell results at exact code revision `9589f17aaaed576708a0d92229e6ed350d0f6a24` (Python 3.12.10): discovery recovery 6/6, HTTP audit 2/2, qualification 23/23, TypeScript typecheck and Vite production build passed. Full `uv run pytest -q`: **233 passed, 0 failed, 1 skipped, 1 warning in 132.09 s**. All seven previous failures resolved. Committed, unstaged and staged `git diff --check` checks passed after fetching upstream main.
- Commands: `uv run pytest -v tests/features/discovery/test_seed_recovery.py`, `uv run pytest -v tests/features/http-audit/test_http_audit_service.py`, `uv run pytest -v tests/features/qualification`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run build`, `uv run pytest -q`, `git diff --check upstream/main...HEAD`, `git diff --check`, `git diff --cached --check`.
- One skip reason not shown in output; Starlette/AnyIO deprecation warning and untracked generated `src/vsph_leads.egg-info/` noted. No production activity. Manual sample/visual acceptance and distinct human review or documented exact-revision narrow risk acceptance for migration/shared-contract changes remain unrecorded.
- Implementation and automated verification complete. Owner requested closure; [implementation PR #27](https://github.com/vsph-global/vsph-leads/pull/27) is open, not merged. At the time of this entry, formal closure was still gated by repository review rules. This documentation-only update did not change the tested code.

### Closure reconciliation — 2026-12-10

- Confirmed that PR #27 was integrated as [upstream commit a1897d57536874e8dfc7a4ac725f2ae594f228a8](https://github.com/vsph-global/vsph-leads/commit/a1897d57536874e8dfc7a4ac725f2ae594f228a8), an ancestor of upstream main at d051f747e8442b7bbce905a18842e3af0d8d98e3. The earlier open-PR status was historical, not current.
- Owner @ThunderKhan directed closure of TCT-015 on 2026-12-10 after being informed of the outstanding human-acceptance requirement and migration/shared-contract review risk. Record this as owner-directed narrow acceptance of the synthetic qualification implementation at the documented tested revision 9589f17aaaed576708a0d92229e6ed350d0f6a24 and integrated commit above, relying on its recorded 233 passing tests and subsequent TCT-018 regression at daf8d29c98100765590d5af3352a3566899b4248 (340 passed, one Windows symlink skip). This is not an independent human review or a claim that unperformed manual visual/sample checks occurred. Historical acceptance checkboxes and evidence are preserved rather than retroactively asserting unrecorded checks.
- Closure applies only to the existing synthetic qualification scope, with its provisional rubric, documented limitations and no production/live-data authorization. It does not approve TCT-018's new migration or concurrency/shared-contract changes. Record reconciliation in the otherwise-needed TCT-018 PR under the ticket workflow; no standalone status PR and no change to qualification code.
