# TCT-003 — Import a seed and find it in the local workspace

- Milestone: M1
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-001](TCT-001-m0-integration.md), [TCT-002](TCT-002-discovery-ux-prototype.md)
- Suggested parallel partner: [TCT-004](TCT-004-a2ui-feasibility.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

First real vertical slice: initialize SQLite, import one synthetic seed via shared CLI/API service, browse it in Discover and reload after restart. Establish minimal extension seams exercised by this path.

## Write boundary

- `src/vsph_leads/**`
- `frontend/**`
- `tests/**`
- `migrations/**`
- `config/**`
- `scripts/**`
- `pyproject.toml`
- `uv.lock`
- `.github/workflows/**`
- `alembic.ini`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Only start after affirmative M0 gate. One intentional shared-foundation slice, no speculative platform/framework.

## Acceptance and verification

- [ ] Clean setup, migration, CLI/API/UI round-trip, validation, deduplication, provenance, stable IDs and local Host/Origin/CSRF; green checks. Freeze feature router/client/worker registration convention, evidence/identity read DTO, migration ownership and dependency versions; publish contract fixtures in tests/contracts. No placeholder pages for all features.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [04_TRD.md](../04_TRD.md), [05_architecture.md](../05_architecture.md), [10_DATA.md](../10_DATA.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
