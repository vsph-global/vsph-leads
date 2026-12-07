# TCT-010 — Configure and preflight OpenAI and local Ollama

- Milestone: M3
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-003](TCT-003-seeded-discovery.md)
- Suggested parallel partner: [TCT-009](TCT-009-browser-audit.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Operator can set/replace masked provider credential or local endpoint, discover models, explicitly test capability and read clear status via CLI/API/UI.

## Write boundary

- `src/vsph_leads/features/provider_settings/**`
- `frontend/src/features/provider-settings/**`
- `tests/features/provider-settings/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Feature-local configuration; no shared dependency changes concurrently. Coordinate pinned dependencies with shared writer before using them; if required serialize.

## Acceptance and verification

- [ ] Mock both native adapter contracts; keys OS store/env, never plaintext/log/prompt; local-only rejects remote/cloud-backed models; no automatic paid call or fallback; missing/unsupported provider clear.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [09_HARNESS.md](../09_HARNESS.md), [04_TRD.md](../04_TRD.md), [12_SECURITY.md](../12_SECURITY.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
