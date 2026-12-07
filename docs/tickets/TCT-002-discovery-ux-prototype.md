# TCT-002 — Validate discovery-first interaction with a fixture prototype

- Milestone: M0
- Track: Fixture-only design
- Status: IN_REVIEW
- Owner: @ThunderKhan
- Branch: `tct/TCT-002-discovery-ux-prototype`
- Base: `4ce4662f0b34dc1467221eeb73a5e65376ab342c`
- Blocked by: None (after planning PR merges and scope is accepted)
- Suggested parallel partner: [TCT-001](TCT-001-m0-integration.md)
- Shared-file writer: No; consume accepted interfaces. Coordinate/serialize any unavoidable shared edit.

## Outcome

Demonstrate Overview, skill chips, stored-vs-new search, result cards, contextual tabs, comparison and optional chat entry with synthetic data in an isolated prototype.

## Write boundary

- `prototypes/discovery/**`
- This ticket record; all other feature paths read-only.
- No shared registration, migration, manifest or contract edits while peer holds the slot; use accepted extension seam or serialize a short integration step in the same PR.

Paths are proposed until verified against the actual tree. No unrelated scaffolding or cross-feature rewrites. No production scaffold, real model calls or shared dependency manifests.

## Acceptance and verification

- [ ] Keyboard and narrow viewport; preserve query/selection/back; empty/partial/blocked/unknown; no fake progress; user can complete a fixture journey without AI. Record owner feedback and agreed route/interaction choices.
- [ ] Demonstrate the outcome at the highest useful public seam; focused regression and applicable negative checks, then existing relevant suite.
- [ ] Verify actual diff against write boundary, compatibility with current upstream and no unauthorized external effects.
- [ ] Record tested revision, commands/results, limitations and applicable human review in the single PR.

Read [workflow](README.md), [parallel rules](PARALLEL.md), [06_design.md](../06_design.md), [16_DISCOVERY_WORKSPACE.md](../16_DISCOVERY_WORKSPACE.md), [15_SKILLS.md](../15_SKILLS.md). Use [ENGINEERING](../../ENGINEERING.md) and actual manifests. All data synthetic unless separately authorized.

## Evidence and handoff

Implemented isolated fixture prototype in [prototypes/discovery](../../prototypes/discovery/README.md). No changes to TCT-001 or shared contracts. Base advanced from 46d86046 to 4ce4662f after TCT-001 merged (#13); intervening four files were disjoint.

- PASS: Chromium/Playwright scripted journey at 1440px and 390px, including search, filters, sort, detail/back/focus, all tabs, comparison, independent save, empty/unknown/blocked records, explicit simulation preview/start/partial/blocked/complete/cancel, assistant disabled/enabled, zero page errors and external HTTP requests. Exact command and tested blob hashes in prototype README.
- PASS: visual inspection of desktop evidence and narrow detail screenshots. Screenshot generation is reproducible from the test.
- NOT RUN: screen reader, full manual keyboard/contrast audit, real Windows browser launch, production regression or TCT-001 suites (outside this isolated prototype). Direct file navigation blocked in sandbox; exact HTML tested through set_content.
- Remaining design scope: exact scroll restoration, deep links, stale/reconnect/error recovery, pagination, review/export mutations, real provider preflight; no production contracts selected. See prototype README for trade-offs.
- Skills read/applied: interface-design, modern-javascript-patterns, accessibility, verification-before-completion. AI-assisted implementation and self-review; no independent human review claimed.
- Owner feedback and approval of route/interaction choices pending. Acceptance boxes deliberately remain unchecked pending full owner review and verification of limitations. No merge authorized.

Implementation PR is the source of exact commit and diff evidence. Next action: coordinator inspects the prototype, reruns browser checks in the actual Windows environment, records feedback and resolves remaining acceptance gaps in this same PR. See [workflow](README.md).
