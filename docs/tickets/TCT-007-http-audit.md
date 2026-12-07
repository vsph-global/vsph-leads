# TCT-007 — Run bounded HTTP screening and inspect evidence

- Milestone: M2
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-005](TCT-005-source-discovery.md), [TCT-006](TCT-006-company-profile.md)
- Suggested parallel partner: [TCT-008](TCT-008-skill-draft.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Audit one resolved company using HTTP-first policy and deterministic checks, persist observations and view in contextual audit/evidence detail via API/CLI.

## Write boundary

- `src/vsph_leads/features/http_audit/**`
- `frontend/src/features/http-audit/**`
- `tests/features/http-audit/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Own network/evidence seam and audit feature, publish accepted read/write interfaces for later browser and contact adapters. No uncontrolled live calls.

## Acceptance and verification

- [ ] Controlled transport checks URL/DNS/redirect/actual egress, limits, robots/policy, statuses; evidence timestamp and coverage; blocked != broken; no raw HTML; artifact safety; negative network tests.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [08_WEBSITE_AUDIT.md](../08_WEBSITE_AUDIT.md), [12_SECURITY.md](../12_SECURITY.md), [10_DATA.md](../10_DATA.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
