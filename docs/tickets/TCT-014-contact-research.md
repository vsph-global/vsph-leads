# TCT-014 — Find public business contact evidence and display uncertainty

- Milestone: M4
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-005](TCT-005-source-discovery.md), [TCT-007](TCT-007-http-audit.md), [TCT-011](TCT-011-durable-run.md)
- Suggested parallel partner: [TCT-013](TCT-013-adaptive-research.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Run bounded public contact research for resolved company, persist supported channels/roles and provenance, view contacts tab and unknowns.

## Write boundary

- `src/vsph_leads/features/contact_research/**`
- `frontend/src/features/contact-research/**`
- `tests/features/contact-research/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Reuse guarded fetch and durable run interface; contact schema changes exclusively in this slot.

## Acceptance and verification

- [ ] No guessed emails, private data or outreach; role/source relevance, attribution, duplicates, unsupported/ambiguous omitted, source access limits, privacy/retention; fixture replay.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [07_DISCOVERY.md](../07_DISCOVERY.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
