# TCT-022 — Launch, back up, restore and schedule a local campaign

- Milestone: M6
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-018](TCT-018-campaign-journey.md), [TCT-020](TCT-020-knowledge-versioning.md)
- Suggested parallel partner: [TCT-021](TCT-021-contextual-assistant.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Operator starts local UI/worker, sees diagnostics, backs up/restores isolated snapshot and schedules a validated campaign after reliability gate.

## Write boundary

- `src/vsph_leads/features/operations/**`
- `frontend/src/features/operations/**`
- `tests/features/operations/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use existing worker/services; schedule only after proven reliability and approved policy; no deployment.

## Acceptance and verification

- [ ] Windows launch/ports/duplicate instance, interruption, SQLite/artifact integrity, safe restore confirmation, schedule timezone/overlap/missed run, no secret backup, host-off behavior; resource limits.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [13_OPERATIONS.md](../13_OPERATIONS.md), [12_SECURITY.md](../12_SECURITY.md), [04_TRD.md](../04_TRD.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
