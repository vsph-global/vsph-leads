# TCT-018 — Launch a full campaign from skill or saved draft

- Milestone: M5
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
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

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
