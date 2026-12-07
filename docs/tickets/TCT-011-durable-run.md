# TCT-011 — Start and recover one deterministic audit run

- Milestone: M3
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-007](TCT-007-http-audit.md), [TCT-008](TCT-008-skill-draft.md)
- Suggested parallel partner: [TCT-012](TCT-012-stored-search-compare.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Save/reopen a minimal reusable campaign draft, confirm validated draft, enqueue durable single audit job, execute with independent worker, expose persisted real SSE/run monitor, cancel and recover after interruption.

## Write boundary

- `src/vsph_leads/features/durable_run/**`
- `frontend/src/features/durable-run/**`
- `tests/features/durable-run/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. One shared writer; minimal durable path not full adaptive agent.

## Acceptance and verification

- [ ] Persist and reload campaign draft without starting; immutable config/version/budgets; idempotent start and writes, leases/fencing, intent/checkpoints, stop reason, reconnect replay, partial/cancel/recover and browser-close tests; no fake progress. Publish reusable job-handler/event/result/checkpoint and budget seam.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [09_HARNESS.md](../09_HARNESS.md), [04_TRD.md](../04_TRD.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
