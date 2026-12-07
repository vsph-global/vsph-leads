# TCT-005 — Discover sourced businesses and persist unique identities

- Milestone: M1
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-003](TCT-003-seeded-discovery.md)
- Suggested parallel partner: [TCT-006](TCT-006-company-profile.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

From approved source or recorded response through normalized candidate/identity persistence to searchable result cards and CLI. Retain unresolved status and provenance.

## Write boundary

- `src/vsph_leads/features/discovery/**`
- `frontend/src/features/discovery/**`
- `tests/features/discovery/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use the shared seed/identity contract; no other feature writes.

## Acceptance and verification

- [ ] Source policy/preflight; quota/blocked/error/unknown; duplicate aliases no duplicate company; source and evidence refs; no invented target. Live permitted source validation only with explicit authorization; recorded transport tests independent.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [07_DISCOVERY.md](../07_DISCOVERY.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
