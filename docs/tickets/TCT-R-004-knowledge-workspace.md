# TCT-R-004 — Manage versioned organizational knowledge with document-like editors

- Milestone / track: TCT-R / Frontend redesign
- Status: DONE (merged)
- Owner: @hardik0924
- Branch: `tct/TCT-R-004-knowledge-workspace`
- Base: `d4d2f19` (merged into `main` via PR #38)
- Blocked by: [TCT-R-001](TCT-R-001-overview-shell.md) — resolved and merged
- Suggested parallel partner: Another feature-local TCT-R slice after R-001, subject to overlap check
- Shared-file writer: Feature-local; no schema or shared writer by default

Read [redesign contract](TCT-R-REDESIGN-CONTRACT.md), [workflow](README.md), [parallel rules](PARALLEL.md), [DESIGN](../../DESIGN.md), [ENGINEERING](../../ENGINEERING.md) and [AGENTS](../../AGENTS.md). These are binding; ticket-specific criteria add to the shared verification gate.

## Outcome

An operator can read, propose, preview and approve structured business knowledge using a Notion-inspired navigation/editor, without needing to hand-write JSON.

## Design and user stories

- Secondary library navigation: service catalog, targeting rules, exclusion rules, qualification rules; each opens readable document-like editor and current approved version, version status/history and pending approvals. Show empty state and first proposal action. Preserve exact knowledge kind, content schema and approval semantics.
- Use purpose-built typed controls per actual accepted schema (service records, conditions, scoring weights/thresholds only if defined). Inspect existing domain validators and example fixtures. Render all supported fields, preserve unknown/forward-compatible fields without silent loss, validate and show field-specific errors. Advanced JSON preview/import/export only if safe/necessary and supported; not primary workflow. No arbitrary rich-text blocks or freeform rules engine.
- Propose immutable version, inspect supported effect preview, compare current approved and pending content (human-readable diff when reliable), confirm approval with reason where supported. No autosaving edits as approved knowledge. If preview describes kind-wide effect rather than exact version impact, label correctly; do not imply actual simulation or recomputation. Old versions readable and immutable, approved one supersedes previous, future campaigns use frozen correct revision, historical runs unchanged.
- Reference Notion document hierarchy and sidebar navigation; primary task is editing real structured data, not recreating all Notion features.

## Write boundary

- `frontend/src/knowledge-versioning/**`, `tests/features/knowledge-versioning/**`; read existing backend schemas, fixtures and approval/preview contracts. Add narrowly scoped read adapter only if demonstrably needed and approved; no new persistence or business rule change.
- No migration, new knowledge types, arbitrary document store, automatic approvals, scoring edits outside approved knowledge workflow or changes to historical campaign snapshots.

## Acceptance and verification

- [ ] All four accepted kinds can be viewed/edited via human-readable fields and produce valid existing typed content; round-trip supported fields and preserve unknowns or block unsupported edits explicitly. Compare serialized fixture to independent expected content.
- [ ] Propose/preview/approve uses existing API and explicit actions; invalid input, stale/pending conflict, no approved version, server error and retry do not change approved content implicitly.
- [ ] Version history shows actual status/digest/timestamps and current approved version; approval supersedes prior version without rewriting history; existing qualification/version/campaign behavior regression verified.
- [ ] Keyboard navigation, labelled fields, accessible validation and focus, long lists/values, narrow layout and reduced motion tested. Screenshots library, editor, change review, approval and error. No JSON as required normal entry.
- [ ] Existing knowledge and relevant qualification/campaign tests plus common gate; no destructive changes to local DB.

## Skill routes and recovery

[interface-design](../../.agents/skills/05-ui-ux/interface-design/SKILL.md), [frontend-design](../../.agents/skills/01-design/frontend-design/SKILL.md), [impeccable](../../.agents/skills/02-anti-slop/impeccable/SKILL.md), [better-layout](../../.agents/skills/03-typography-color/better-layout/SKILL.md), [better-typography](../../.agents/skills/03-typography-color/better-typography/SKILL.md), [better-ui](../../.agents/skills/05-ui-ux/better-ui/SKILL.md), [better-accessibility](../../.agents/skills/16-accessibility/better-accessibility/SKILL.md), [react-state-management](../../.agents/skills/06-frontend/react-state-management/SKILL.md), [composition-patterns](../../.agents/skills/06-frontend/composition-patterns/SKILL.md), [tdd](../../.agents/skills/10-testing/tdd/SKILL.md), [playwright](../../.agents/skills/10-testing/playwright/SKILL.md), [spec-to-code-compliance](../../.agents/skills/12-code-review/spec-to-code-compliance/SKILL.md), [verification-before-completion](../../.agents/skills/09-engineering/verification-before-completion/SKILL.md). Read exact files and applicable references before the relevant phase. Use the shared contract's recovery loop whenever stuck; reopen the ticket, design/engineering source and actual public contract before changing direction. Log actual skills read and applied. No automatic tool installation or external service use.

## Evidence and handoff

Pending: owner, branch/base, exact tested SHA, source and visual baseline, implementation, tests, visual review, skills/references used and human acceptance. No checks run and no completion claimed. Record PASS/FAIL/BLOCKED/NOT RUN and evidence in the single implementation PR. Use rollback described above and shared contract; DONE (on merge) only after required evidence and acceptance.

## Detailed visual acceptance

- [ ] Read and implement the applicable screen contract, shared layout, state/motion matrix and visual finish gates in [TCT-R-UI-UX-SPEC.md](TCT-R-UI-UX-SPEC.md); attach the required before/after review packet, actual findings and recapture evidence. Record missing checks honestly; visual approval is not implied by a passing build.

## Supplemental skill-derived acceptance

Focused references: [charles-design-laws](../../.agents/skills/05-ui-ux/charles-design-laws/SKILL.md), [charles-design-tips](../../.agents/skills/05-ui-ux/charles-design-tips/SKILL.md), [state-machine](../../.agents/skills/05-ui-ux/state-machine/SKILL.md), [narrow-react-prop-types](../../.agents/skills/06-frontend/narrow-react-prop-types/SKILL.md), [web-design-guidelines](../../.agents/skills/05-ui-ux/web-design-guidelines/SKILL.md), [screen-reader-testing](../../.agents/skills/16-accessibility/screen-reader-testing/SKILL.md). Read the original files when working on the relevant concern; follow [section 8 of the UI/UX specification](TCT-R-UI-UX-SPEC.md#8-supplemental-skill-derived-quality-requirements-catalog-review). Reuse the existing test and review packet, no new PR or framework.

- [ ] Review field grouping and readable document structure, persistent labels, correct current version and actual approval consequence. Test all four schema-backed editors, long names/rules, empty/pending/conflict/error/approved states, strict live field props and field validation focus/announcement. Preserve unsaved edits on routine navigation or explicitly warn only if loss would occur; keep approval visually separate from edit/save and never imply approval from proposal.
