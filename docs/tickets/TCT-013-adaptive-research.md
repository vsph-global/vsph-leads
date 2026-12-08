# TCT-013 — Run one bounded model-assisted company investigation

- Milestone: M3
- Track: Core
- Status: DONE (on merge)
- Owner: @ThunderKhan
- Branch: `tct/TCT-013-adaptive-research`
- Base: `1e296ca0d2a03219cbb2c1b3de679c870f123f6f`; synchronized upstream `ed3eb04454ccf88545cca3aee2f2458f4d4d5a72` (TCT-014 PR #25)
- Blocked by: [TCT-010](TCT-010-provider-settings.md), [TCT-011](TCT-011-durable-run.md)
- Suggested parallel partner: [TCT-014](TCT-014-contact-research.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Use chosen provider within durable job handler to investigate one company from scoped evidence, produce typed assessment and inspect trace/stop reason.

## Write boundary

- `src/vsph_leads/features/adaptive_research/**`
- `frontend/src/features/adaptive-research/**`
- `tests/features/adaptive-research/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Reuse TCT-011 durable checkpoint/usage/result contract; no shared migration; if missing, coordinate compatibility before start, not private parallel schema.

Actual feature-local backend path follows the repository's implemented flat layout: `src/vsph_leads/adaptive_research/**` (as with `http_audit`, `durable_run` and `contact_research`). No shared path change is authorized by this clarification.

## Acceptance and verification

- [x] Typed tool policy, reserve/persist/execute/commit, evidence ownership, unknowns, no-progress/limits/cancel, repair bound, malformed/injected output, ambiguous usage, recovery; mocked OpenAI/Ollama; deterministic comparator. Automated synthetic coverage passed at the tested revision; human risk review remains pending.
- [x] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite. Production loopback browser and independent worker test passed; no real provider inference.
- [x] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects. Coordinated shared integration followed TCT-014 merge; synthetic-only boundary retained.
- [x] Record tested revision, commands/results, limitations and applicable human review in the single PR. Owner acceptance recorded below; include this record in the implementation PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [09_HARNESS.md](../09_HARNESS.md), [12_SECURITY.md](../12_SECURITY.md), [11_EVALUATION.md](../11_EVALUATION.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

### Feature-local increment (not the complete outcome)

- Actual flat path: `src/vsph_leads/adaptive_research/decisions.py`; unique focused test module: `tests/features/adaptive-research/test_adaptive_decisions.py`. No shared files, peer feature files, migrations or dependencies changed.
- Native single-decision mock normalization for OpenAI Responses and Ollama chat, versioned strict Pydantic tool/final/inconclusive proposals, bounded JSON, unique IDs, fixed lookup tool, scoped reference authorization and finding-only assessment selection. No dispatch or persistence. Caller must provide authoritative scoped evidence and observed IDs; this is not yet proof of database ownership or measured coverage.
- Tested source revision `399135bf437003d8cbb7848de5344537e5dc9b5f`: isolated Linux scratch tree, Python 3.13.5, Pydantic 2.13.5, pytest 9.0.2. `PYTHONPATH=src python -m pytest -q tests/features/adaptive-research/test_adaptive_decisions.py`: **24 passed**. `python -m compileall -q src tests`: PASS in scratch tree. Published blob hashes match the tested local files (source `29bb160b65ee8dded2164a88f49aaecb9bfea8a2`, tests `a91360b76ac00d450e2cf8ac8c1d07437d062711`). Full repository suite, Windows, CI, browser, worker, SSE, recovery, database integration and actual provider requests: NOT RUN. No external inference or credentials used.
- Environment: connector-only GitHub read/write; direct clone failed DNS resolution. Both remote main revisions matched the base at orientation. Local checkout/worktree and unpublished peer changes could not be inspected. Reading of all required source, docs and fixtures was not completed. No acceptance claimed.

### Shared integration proposal (requires serialized coordination with TCT-014)

- Preserve audit JSON shape and old rows. Add explicit handler-specific typed config, checkpoint and result variants; dispatch by frozen handler ID in the existing worker. Keep one run/job/event store.
- Add a fenced atomic advance operation to commit checkpoint, budget counters and event batch together; enforce actual lease expiry as well as owner/token/state. Check cancellation and deadline before dispatch and before commits. Existing audit behavior must remain compatible.
- Track reservation, dispatch, confirmed result and ambiguous usage; no blind retry of an ambiguous model dispatch. Local read actions may replay with stable action IDs and the same reservation. Keep terminal records immutable.
- Serialize shared store/worker/API/registry/frontend registrations after peer coordination; do not enable real inference or globally enable skills. No shared integration is included in this increment.

### Second feature-local increment (2026-12-08)

- Prior revision `d95cde4c656254e70ea36bca69f114054e1a3d73`: operator-supplied Windows Python 3.12.10 output reports **163 passed, 1 skipped, 0 failed** after frontend build; 24 focused tests and 15 M0 runtime tests passed, typecheck/build/diff check passed. The only skipped test concerned symlink creation on that Windows host. This evidence applies to the prior revision only.
- Added pure adaptive transitions (`steps.py`), native mock request construction (`requests.py`), a scoped read adapter to existing AuditService (`evidence.py`), and one reserved-effect execution seam using the accepted provider transport interface (`effects.py`). No second worker, store, migrations or dependency changes. Deny unknown native tools without repair, require native tool envelopes, track attempted/confirmed/ambiguous calls and reported tokens, bound model/tool/repair/no-progress steps, reject foreign or unmeasured finding evidence, and stop conservatively on interrupted effects. Comparator returns sorted measured finding IDs from the identical evidence scope; not a qualification or model-quality benchmark.
- Isolated scratch-tree test revision `8b0dcba6d64b62dbd322edeee51d99d6989640df`: Python 3.13.5, Pydantic 2.13.5, pytest 9.0.2; `PYTHONPATH=src python -m pytest -q tests/features/adaptive-research` at that revision: **44 passed**; `python -m compileall -q src tests`: PASS. All nine source/test file blob hashes independently matched the tested local copies. A later commit `7ea1c2b7db9bb2ccd0ae12a6ab84b9fb5602ebae` adds two parametrized stored-audit integration cases; these are NOT RUN in this environment and require the full checkout. New Windows regression, browser, CI and actual durable worker verification: NOT RUN. Direct GitHub clone still fails DNS; local Windows and unpublished peer state are inaccessible.
- Mock execution is limited to a single persisted-intent effect; the caller is responsible for atomic fenced persistence, actual expiry/deadline checks, dispatch/commit cancellation checks and preventing repeat dispatch. The state is an in-memory feature value, not a new checkpoint store or a finalized shared DTO. The read adapter is limited to one explicitly selected eligible synthetic HTTP audit from the most recent 20 audit records; no live web retrieval, provider credentials, live inference, identity/browser evidence integration or business-data transfer. Real transport is rejected before inference dispatch.
- Confirmed actual overlapping paths on official peer branch `tct/TCT-014-contact-research`: durable_run contracts/jobs/service/store/worker, app registration, registry, migration and company profile. Peer branch is not yet merged into upstream main at the time of inspection. Do not edit these shared paths while the peer holds the slot. TCT-016 branch currently has independent overview files only. Shared integration needs a coordinated slot and fresh upstream synchronization.

### Previous outstanding items (superseded by the integration below)

Integrate with the existing independent durable worker (typed config/checkpoint/result and atomic fenced advance, persisted usage/events, cancellation/deadline/recovery and replay), approved synthetic preflight/capability, broader scoped evidence if required, complete assessment and baseline evaluation contract, contextual frontend/SSE, real database integration tests, full Windows regression and security/risk acceptance. No public application demonstration or downstream TCT-015/TCT-018 contract is ready. An earlier upstream PR attempt returned HTTP 403; no PR is known to have been created. Keep implementation incomplete and not merge-ready. No live inference or automatic merge.


### Integrated implementation after TCT-014 (2026-12-08)

- TCT-014 merged upstream in PR #25 at `ed3eb04454ccf88545cca3aee2f2458f4d4d5a72`. Fork main fast-forwarded to that revision; feature history preserved by two-parent merge `1c223aa77edd2756c98590e1e8505e879bbde2bd`. The remote merge diff retained exactly the 11 independent TCT-013 paths. No merge to upstream main by this ticket.
- Reused TCT-014's generalized handler dispatch and existing run/draft/job/event JSON storage. Added adaptive config/checkpoint/result variants, scoped stored HTTP audit selection, mock capability preflight through TCT-010's Adapter with fixed local fixtures, explicit provider/model snapshot, bounded one-action reservations, atomic fenced checkpoint/usage/event commits, deadline and cancellation checks, conservative pending-intent recovery, and terminal assessment/stop reason. No new worker process, store, migration, dependency or provider transport capable of external dispatch. Existing audit/contact JSON contracts retained.
- Shared integration: durable_run contracts/service/store/worker, skill registry, company-profile tab registration and durable frontend history handling. Contact UI/API changes are limited to correctly filtering mixed-handler histories and typing the contact result shape, not contact extraction, storage or policy. No change to TCT-014 migration or business logic. All shared edits occurred after the reported TCT-014 merge and current upstream verification.
- Company profile Investigation tab: select stored audit and one mock provider/model, freeze budgets, save draft, explicitly confirm start, observe queued state and persisted SSE events, request cancellation, inspect evidence references/provenance, unknowns and comparison, reopen stored runs. Preview remains non-executing. Actual provider configuration/inference stays unauthorized. TCT-010 metadata authorization was not enabled.
- Comparison: identical frozen HTTP scope, measured finding IDs, omitted/additional IDs, unmeasured/unknown evidence, deterministic rule version, zero comparator model/tool/HTTP usage, adaptive attempted/confirmed/ambiguous usage. Fixture transport is deterministic and reports zero actual tokens; no real model-quality or qualification claim. One explicitly selected eligible synthetic audit, up to 32 evidence IDs and bounded context. No identity/browser/contact acquisition or external research; no opportunity score or outreach.
- Fresh isolated Linux verification after the integration-related feature changes: `PYTHONPATH=src python -m pytest -q tests/features/adaptive-research` on the scratch subset: **47 passed** (Python 3.13.5, Pydantic 2.13.5, pytest 9.0.2); compileall on that subset PASS. Published source hashes checked against local copies, including TCT-010 Adapter and mock preflight. This is not a full checkout: actual integrated worker/store, database/API, browser/SSE, TypeScript build and predecessor regression are NOT RUN here. Added stored-audit (2), worker/recovery/deadline/cancellation/mixed-history (12), and real loopback browser (1) cases for the full checkout. Expected focused collection 62; count is not a test result. GitHub push workflow/status queries for executable revision `ae09100a291ef910dd61b524d061aba67ddca521` returned no runs/checks. Direct clone remains unavailable (DNS); Windows workspace inaccessible.
- Limitations: pending model/tool intent after interruption is treated as ambiguous, even when crash might have occurred just before dispatch, because no dispatch proof exists; no blind replay. Committed ready/tool-ready checkpoints may resume. No guarantee of exact-once external billing, actual capability or model performance. Corrupt structurally readable adaptive state is refused without fabricated assessment; malformed DB JSON is not comprehensively repaired. Full integrated test, security and human risk review remain required before acceptance. Prior 163-pass Windows report applied to `d95cde4` only.

### Verification and acceptance gate

Run from the synchronized TCT-013 Windows worktree: `uv sync --locked --extra test`, `npm --prefix frontend ci`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run build`, `uv run pytest tests/features/adaptive-research -q --tb=short -rs`, `uv run pytest -q --tb=short -rs`, `uv run python -m compileall -q src tests`, M0 runtime unittest discovery, and `git diff --check upstream/main...HEAD`. Record exact tested revision, any failures/skips, browser evidence and independent/human review in the single implementation PR. No acceptance checkbox is claimed until fresh integrated verification. No automatic merge.

### Windows verification and browser accessibility correction (2026-12-08)

- Operator log on `e3eb85602cec6a6b23f972c4050515ecd023b02e`: local/fork/upstream main synchronized at `ed3eb04454ccf88545cca3aee2f2458f4d4d5a72`; locked Python dependencies and npm ci, TypeScript typecheck and production build all PASS. Focused Windows pytest: **61 passed, 1 failed**, 40.40 s, one existing AnyIO deprecation warning. All backend and stored-audit integration cases passed; loopback browser test timed out waiting for exact Stored audit label before any draft mutation. Fail-fast script stopped before remaining regression suites.
- Reproduced the label problem in local Chromium/Playwright using the same nested label/select markup: exact label matches 0 before, 1 after an explicit associated sibling label; selecting a fixture option succeeds. Corrected both select labels with React useId and explicit htmlFor/id; browser test now additionally verifies exact accessible names and selected values. This isolated reproduction is not a full browser acceptance run. Rebuild and rerun the complete focused and regression suites on the new revision before acceptance; do not merge on the earlier result.

### Final automated Windows verification (2026-12-08)

- Exact executable and tested revision: `bbdffc0696ae83bd52d62c6d3beedb641ec3dfc0`; operator-supplied PowerShell transcript, Windows Python 3.12.10 / pytest 9.0.2 / Vite 6.4.6. Local and origin feature HEAD matched; worktree clean after generated egg-info cleanup. Upstream and fork main previously synchronized at `ed3eb04454ccf88545cca3aee2f2458f4d4d5a72`. Connector comparison following the transcript confirmed upstream main unchanged and feature branch 22 commits ahead, 0 behind before this documentation-only update.
- `npm --prefix frontend run typecheck`: PASS; `npm --prefix frontend run build`: PASS. Previously failing browser test rerun via `uv run pytest tests/features/adaptive-research/test_adaptive_browser.py -v --tb=short -rs`: **1 passed**, 6.31 s. Full TCT-013 focused suite: **62 passed**, 13.13 s. TCT-014 contact: **9 passed**, 8.29 s. Durable run: **13 passed**, 11.91 s. Provider settings: **32 passed**, 6.54 s. Each feature suite used `uv run pytest tests/features/<feature> -q --tb=short -rs`.
- `uv run pytest -q --tb=short -rs`: **210 passed, 1 skipped, 0 failed**, 117.00 s. Skip: `tests/features/browser-audit/test_browser_artifacts.py:44`, symlink creation unavailable on this host. Existing Starlette/AnyIO BlockingPortal deprecation warning (one per invocation). `uv run python -m compileall -q src tests`: PASS. From `spikes/m0/runtime`, `uv run python -m unittest discover -s tests -v`: **15 passed**, 5.002 s. `git diff --check upstream/main...HEAD`: PASS. Focused counts overlap full pytest suite; 225 distinct passing tests including M0 runtime. All executed checks in the supplied transcript succeeded.
- Actual feature diff contains 26 paths, including the ticket, adaptive implementation/tests and the previously identified shared durable contracts/service/store/worker, skill registry, company profile, and audit/contact history API/UI changes. No migrations, manifest or dependency modifications in TCT-013 relative to synchronized main. No external provider inference authorized; mock-only scope and earlier documented limitations remain. Automated checks are not independent human review or proof of live model capability.
- Remaining acceptance gate: distinct human review of shared contracts, concurrency/lease fencing, security and mocked model policy, or exact-revision documented narrow risk acceptance per ticket workflow; record that decision in the single implementation PR. Previous upstream PR creation attempts returned HTTP 403 from the integration, so no PR was opened by the agent. Keep IN_REVIEW; no automatic merge, no DONE claim, and no downstream prerequisite acceptance until the human gate and upstream merge. This evidence update changes documentation only, not the tested executable source.

### Owner acceptance and closure (2026-12-08)

- Following the reported full Windows verification and disclosure of the remaining human risk gate, the ticket owner @ThunderKhan explicitly requested moving TCT-013 from IN_REVIEW to DONE and preparing the implementation PR. This is recorded as owner-directed narrow acceptance of tested executable revision `bbdffc0696ae83bd52d62c6d3beedb641ec3dfc0` for the synthetic-only scope described above, including the coordinated shared durable contract, lease/concurrency and mock-provider changes and their documented limitations. No independent peer/security review is claimed. No waiver of technical checks or authorization for real inference, live acquisition, cost, outreach or production deployment is implied.
- Earlier pending-verification/acceptance notes are historical. Status is DONE (on merge) on the feature branch, not yet merged upstream. The human maintainer must publish and merge the single implementation PR; prior connector creation attempts returned HTTP 403. This closure update is documentation only; no executable source changed after the passing test run. Do not claim upstream completion until the PR merges.
