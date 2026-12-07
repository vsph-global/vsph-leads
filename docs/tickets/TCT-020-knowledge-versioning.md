# TCT-020 — Edit and validate versioned service and targeting rules

- Milestone: M5
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-015](TCT-015-qualification.md), [TCT-018](TCT-018-campaign-journey.md)
- Suggested parallel partner: [TCT-019](TCT-019-review-export.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

View/edit approved versioned VSPH service catalog, exclusion and rule definitions, preview effect and select version for future campaign.

## Write boundary

- `src/vsph_leads/features/knowledge_versioning/**`
- `frontend/src/features/knowledge-versioning/**`
- `tests/features/knowledge-versioning/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No hidden rerank of old results; one shared config/migration writer.

## Acceptance and verification

- [ ] Validate input and references; immutable historical run/score version; invalid rules rejected; no confidential data in Git; operator approval before new rule applied.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [03_PRD.md](../03_PRD.md), [10_DATA.md](../10_DATA.md), [09_HARNESS.md](../09_HARNESS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
