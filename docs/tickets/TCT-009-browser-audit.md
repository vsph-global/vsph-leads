# TCT-009 — Inspect sampled desktop and mobile website evidence

- Milestone: M2
- Track: Core
- Status: OPEN (dependency-gated)
- Owner: Unassigned
- Blocked by: [TCT-007](TCT-007-http-audit.md)
- Suggested parallel partner: [TCT-010](TCT-010-provider-settings.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Select deeper audit for a company, use controlled browser fixtures, persist measurements and safe screenshot artifacts; inspect viewport/timestamp/coverage.

## Write boundary

- `src/vsph_leads/features/browser_audit/**`
- `frontend/src/features/browser-audit/**`
- `tests/features/browser-audit/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use HTTP/evidence contract; add approved dependency through shared-writer window if necessary; no full Lighthouse guarantee.

## Acceptance and verification

- [ ] Bound pages, time, resources, public-only egress including subresources, safe artifact paths; missing/blocked/untested explicit; test screenshot and cleanup, no intrusive scans.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [08_WEBSITE_AUDIT.md](../08_WEBSITE_AUDIT.md), [12_SECURITY.md](../12_SECURITY.md), [13_OPERATIONS.md](../13_OPERATIONS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).
