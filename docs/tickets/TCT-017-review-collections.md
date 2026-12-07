# TCT-017 — Save and review qualified leads with audit history

- Milestone: M4
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-015](TCT-015-qualification.md)
- Suggested parallel partner: [TCT-018](TCT-018-campaign-journey.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Save/unsave membership, approve/reject/defer with reason, and view review queue/history from Discover or Collections.

## Write boundary

- `src/vsph_leads/features/review_collections/**`
- `frontend/src/features/review-collections/**`
- `tests/features/review-collections/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Own collection/review persistence and shared migrations this slot; no export or outreach.

## Acceptance and verification

- [ ] Idempotent membership; human review separate from classification and evidence; stale/duplicate actions denied or reconciled; persist across restart; accessible controls, no inference.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [06_design.md](../06_design.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
