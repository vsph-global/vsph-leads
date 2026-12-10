# TCT-018 — Launch a full campaign from skill or saved draft

- Milestone: M5
- Track: Core
- Status: IN_REVIEW (implementation and automated verification complete; human acceptance and merge pending)
- Owner: @ThunderKhan
- Blocked by: [TCT-005](TCT-005-source-discovery.md), [TCT-008](TCT-008-skill-draft.md), [TCT-011](TCT-011-durable-run.md), [TCT-013](TCT-013-adaptive-research.md), [TCT-014](TCT-014-contact-research.md), [TCT-015](TCT-015-qualification.md)
- Suggested parallel partner: [TCT-017](TCT-017-review-collections.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Compose discovery→identity→screen/audit→bounded investigation→qualification/contact with frozen campaign and budget; preview, explicit launch, stream partial leads and inspect final status.

## Write boundary

- `src/vsph_leads/features/campaign_journey/**`
- `frontend/src/features/campaign-journey/**`
- `tests/features/campaign-journey/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use existing run/campaign snapshot contract and skill draft; no new schema concurrently. If reusable campaign persistence is not supported, negotiate a serial shared slot rather than duplicate.

## Acceptance and verification

- [ ] Real multi-candidate synthetic end-to-end run; target/queue exhaustion, duplicates, quota, cancel/recovery, provider/source policy, immutable settings, same CLI/UI engine; independent component failures retained.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [02_MVP.md](../02_MVP.md), [05_architecture.md](../05_architecture.md), [09_HARNESS.md](../09_HARNESS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

- Branch: `tct/TCT-018-campaign-journey`; upstream base: `d051f747e8442b7bbce905a18842e3af0d8d98e3`.
- Coordinated shared-write slot covers durable worker, migration, app/CLI registration and UI compatibility; TCT-019 remains separate. Actual campaign paths are `src/vsph_leads/campaign_journey/` and `frontend/src/campaign-journey/`.
- Owner-reported prior verification: `f9da0ec83f99f04888a3be10eee02a03f0ad52d6`, 327 passed, 1 skipped (Windows symlink), 1 dependency warning. New browser orchestration, public launch and monitoring, CLI/API/SSE, ranked result reads and frontend are published but not runtime verified.
- Consolidated verification: [verify.ps1](../../tests/features/campaign-journey/verify.ps1). [Demo and contract notes](../../src/vsph_leads/campaign_journey/README.md).
- No production effects, live source acquisition, paid model calls, outreach or deployment authorized. At initial publication TCT-015 canonical status was IN_REVIEW; see the closure reconciliation below.
- Connector-only work; no local checkout execution, completed documentation/independent review or manual visual acceptance claimed. Manual visual acceptance, independent review, PR and integration pending; keep final acceptance gated.

### Consolidated automated verification

- Owner-supplied Windows PowerShell output at exact tested revision `daf8d29c98100765590d5af3352a3566899b4248` (Python 3.12.10): the previously failing Chromium UI test passed in 12.77 s; locked dependency installation, npm ci (0 reported vulnerabilities), TypeScript typecheck, Vite build, upstream ancestry and all three diff checks passed. Full pytest: **340 passed, 0 failed, 1 skipped, 1 warning in 213.50 s**.
- The one skip is `tests/features/browser-audit/test_browser_artifacts.py:44`: symlink creation unavailable on this Windows host. The warning is Starlette's deprecated AnyIO BlockingPortal alias. Generated untracked `src/vsph_leads.egg-info/` is not part of the implementation.
- The previous consolidated run at `b98ae92c3987964820256284aca36f1228578360` passed 339 tests with one failure in UI test loopback DNS configuration. The test-only correction at the tested revision permits the exact loopback host and disables proxy use while preserving the browser sandbox and request guard.
- Automated multi-candidate API/CLI and real UI operator journeys, cancellation, migration and recovery tests passed. No manual management demo or independent human review is inferred from this result. At the time of automated verification, TCT-015 closure was outstanding. No PR had been opened or merged.

### Dependency closure reconciliation — 2026-12-10

- Owner directed TCT-015 closure following disclosure of its outstanding acceptance record. Its already-integrated PR #27 and tested revision are documented in the [TCT-015 closure record](TCT-015-qualification.md). This documentation-only reconciliation is included in this otherwise-needed PR; the upstream ticket will reflect it on merge. TCT-018's own review and acceptance remain separate and pending.
