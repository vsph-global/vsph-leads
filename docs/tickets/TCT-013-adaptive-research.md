# TCT-013 — Run one bounded model-assisted company investigation

- Milestone: M3
- Track: Core
- Status: IN_REVIEW (draft; implementation incomplete, not merge-ready)
- Owner: @ThunderKhan
- Branch: `tct/TCT-013-adaptive-research`
- Base: `1e296ca0d2a03219cbb2c1b3de679c870f123f6f`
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

## Acceptance and verification

- [ ] Typed tool policy, reserve/persist/execute/commit, evidence ownership, unknowns, no-progress/limits/cancel, repair bound, malformed/injected output, ambiguous usage, recovery; mocked OpenAI/Ollama; deterministic comparator.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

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

### Outstanding

Provider request construction/reuse and usage normalization, real stored identity/HTTP/browser evidence tools, bounded model/tool loop and repair, deterministic comparator, durable integration, preflight, skill registry, UI, complete test matrix, independent review and scoped human risk acceptance remain incomplete. No demonstration or downstream TCT-015/TCT-018 contract is ready. Keep this PR draft until the vertical slice and verification are complete; do not merge.
