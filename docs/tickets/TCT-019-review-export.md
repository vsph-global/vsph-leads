# TCT-019 — Export selected sourced opportunities safely

- Milestone: M5
- Track: Core
- Status: IN_REVIEW (owner-verified automated checks; PR publication and human acceptance pending)
- Owner: @ThunderKhan
- Blocked by: [TCT-017](TCT-017-review-collections.md) — merged through PR #28
- Suggested parallel partner: [TCT-020](TCT-020-knowledge-versioning.md)
- TCT-018: merged through PR #30; shared registration window available
- Shared-file writer: minimal serialized registration only; consume accepted interfaces.

## Outcome

Preview filtered/selected CSV/JSON, confirm public-contact inclusion, export with stable IDs, review state and evidence references; same CLI/API selection rules.

## Write boundary

- `src/vsph_leads/review_export/**`
- `frontend/src/review-export/**`
- `tests/features/review-export/**`
- This ticket record; all other feature paths read-only.
- Minimal registration changes in `src/vsph_leads/app.py`, `src/vsph_leads/cli.py`, and `frontend/src/company-profile/CompanyProfile.tsx` are included after TCT-018 merge; no migration, manifest or shared contract edits.

Paths reflect verified flat feature layout. No unrelated scaffolding or cross-feature rewrites. Read-only export services; no parallel migration.

## Acceptance and verification

- [x] Exact selection/order/count, formula injection, bounds, privacy, unknowns, no secrets, approval vs unreviewed distinguishable; empty/error cases, no inference.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record applicable human review and final acceptance in the single PR; automated evidence below.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md), [02_MVP.md](../02_MVP.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

- Implementation branch: `tct/TCT-019-review-export`. Verified upstream/fork base: `ee3a69c02ea4303ec05997812878010062946b5f` (PR #30). Prior feature-local base: `d051f747e8442b7bbce905a18842e3af0d8d98e3`.
- Feature-local service, strict selection/confirmation contracts, CSV/JSON serialization, router, CLI adapter and contextual React panel authored. TCT-018 immutable contact-snapshot support and scoped regression authored; shared registrations applied on the verified base. No migrations. Git blob hashes of implementation and tests match the integration archive; documentation updated to reflect the direct branch workflow.
- Reduced Linux SQLite harness: `PYTHONPATH=src pytest -q tests/features/review-export/test_review_export_service.py` — 18 passed on the earlier feature-local implementation. Exact upstream qualification DTO/scoring/contact extractor blob hashes verified; reduced schema harness is not the actual Alembic migration chain. No full application or Windows result claimed.
- Owner-provided Windows PowerShell verification, 10 December 2026: original implementation revision `bd26722277460d00a8e2b436ed6940b60dd15f35` passed locked dependency setup, Chromium installation, `npm --prefix frontend ci`, `npm --prefix frontend run typecheck` and `npm --prefix frontend run build`. Initial focused and full suites each had one failure: the new regression attempted deletion of an immutable contact snapshot; the real TCT-018 trigger correctly rejected it.
- Tested code revision `ae55086dd0ab7e79e72a7cfa761eea2f363363cc` fixes the test only: exercise missing snapshot before insertion, reject stale preview, preserve immutable snapshot after attempted deletion. No production code, migration, frontend or dependency changes from the original revision.
- Owner rerun at that exact revision: `uv run pytest -q tests/features/review-export` — **22 passed**, 9.82 s; `uv run pytest -q` — **362 passed, 1 skipped**, 269.34 s; `git diff --check` — exit 0. Both suites reported the existing Starlette/AnyIO deprecation warning. Skip reason was not supplied in the transcript; no claim of skip coverage. Registered API, CLI and browser tests passed as part of the focused suite.
- Connector comparison confirmed the tested branch is two commits ahead and zero behind fork main, and upstream main remains `ee3a69c02ea4303ec05997812878010062946b5f`. Changed paths remain within ticket-local files and the three authorized registration paths. This evidence-only commit does not modify tested code. Manual visual acceptance, distinct human security review or documented exact-revision narrow risk acceptance, and PR publication/merge remain pending. No automatic merge.
- See [feature documentation](../../src/vsph_leads/review_export/README.md) for interfaces, limits, integration, verification and risk notes. TCT-024 should evaluate exact selection, stale confirmation, independent human decisions, formula handling, evidence provenance and contact suppression after integration.
- Do not merge or mark DONE until current upstream regression/security/human review evidence is recorded.
