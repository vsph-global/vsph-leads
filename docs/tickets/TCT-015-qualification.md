# TCT-015 — Produce evidence-backed opportunity ranking

- Milestone: M4
- Track: Core
- Status: IN_PROGRESS (partial implementation)
- Owner: @ThunderKhan
- Blocked by: [TCT-013](TCT-013-adaptive-research.md), [TCT-014](TCT-014-contact-research.md)
- Suggested parallel partner: [TCT-016](TCT-016-overview.md)
- Shared-file writer: Eligible for the shared-write slot when coordinated; exact paths confirmed on start.

## Outcome

Apply versioned deterministic qualification and score interval to supported findings, persist opportunity and expose ranked cards with separate health, confidence, intent and review state.

## Write boundary

- `src/vsph_leads/features/qualification/**`
- `frontend/src/features/qualification/**`
- `tests/features/qualification/**`
- This ticket record; all other feature paths read-only.
- Shared registration, migrations, manifests or contracts only if needed for this outcome and explicitly coordinated under [parallel rules](PARALLEL.md).

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. Use provisional approved-for-test rubric, no claims of calibration; freeze rules/version and publish opportunity read DTO.

## Acceptance and verification

- [ ] Eligibility gates, missing/contradictory evidence, unknown bounds and conservative rank, reproducible rubric, no sale probability, contact absence alone not rejection; reviewed sample and negative tests.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [10_DATA.md](../10_DATA.md), [11_EVALUATION.md](../11_EVALUATION.md), [03_PRD.md](../03_PRD.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Pending: owner, branch/base, implementation/test evidence, review and integration. No tests or completion claimed. Update this record in the implementation PR only; see [workflow](README.md).


### Partial implementation — 2026-12-08

- Branch: `tct/TCT-015-qualification`; base: `2f6acb01d9bcf6633b4ca7ce68dade0a26f159a4` (verified upstream and fork main).
- Feature paths follow the actual flat source layout: `src/vsph_leads/qualification/` and `tests/features/qualification/`.
- Implemented an isolated experimental arithmetic and gate-combination seam. Inputs must be validated by a future trusted service; this is **not** an authoritative evidence resolver or public mutation API.
- Fixed denominator, unknown bounds 0–100, weighted coverage, integer arithmetic before display conversion, explicit failure-before-unknown-before-band precedence. Non-applicable factors remain unknown under this provisional rubric; no renormalization.
- Ranking only for qualified results: lower bound, confidence, recency, stable ID. No probability-of-sale interpretation.
- Local isolated Python 3.13.5 scratch execution (not a repository checkout): `PYTHONPATH=src pytest -q tests/features/qualification/test_qualification_scoring.py`: initial missing-module collection failure, then 19 passed. Not a locked dependency, Windows, integration, or browser run.
- Read START, ticket and parallel rules, relevant qualification sections of PRD/data, implement/tdd/verification-before-completion skills, and selected predecessor contracts. Full required document/source review remains incomplete.
- No shared registration, migrations, frontend or TCT-016 edits. The overview branch has feature-local changes; uncommitted teammate intent cannot be inspected.
- Remaining: authoritative stored evidence/identity gates, service mapping and factor rubrics, persistence and history, canonical opportunity DTO, API/CLI, frontend, contract fixtures, full repository regression, review and owner acceptance. No application demonstration or completion claim.
- **Do not merge this partial branch or unblock dependent tickets on this evidence.** No PR opened; no production policy approved.
