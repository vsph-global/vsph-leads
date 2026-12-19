# TCT-R-006 — Manage system operations in an organized administration workspace

- Milestone / track: TCT-R / Frontend redesign
- Status: DONE (merged)
- Owner: @hardik0924
- Branch: `tct/TCT-R-006-operations-workspace`
- Base: `acb9899` (merged into `main` via PR #39)
- Blocked by: [TCT-R-001](TCT-R-001-overview-shell.md) — resolved and merged
- Suggested parallel partner: Another feature-local TCT-R slice after R-001, subject to overlap check
- Shared-file writer: Feature-local; coordinate provider entry link/shared shell if needed

Read [redesign contract](TCT-R-REDESIGN-CONTRACT.md), [workflow](README.md), [parallel rules](PARALLEL.md), [DESIGN](../../DESIGN.md), [ENGINEERING](../../ENGINEERING.md) and [AGENTS](../../AGENTS.md). These are binding; ticket-specific criteria add to the shared verification gate.

## Outcome

An operator can inspect local system health, configure supported providers, manage scheduled campaigns and create/validate backups from a compact CRM-like administration workspace without misrepresenting capabilities or weakening remediation safeguards.

## Design and user stories

- Internal sections: General/health, Providers, Workers, Schedules, Storage, Diagnostics; use secondary navigation or tabs, not decorative KPI cards. Sections may be combined or omitted when no real contract; never show a dead Start Worker/diagnostics button. General shows actual db/schema, worker health (including stopped/stale/unverified), provider state, local/synthetic scope, check timestamp and next action.
- Reuse provider settings for supported configured providers only; masked credentials, explicit connection tests through existing controls, no secret in UI history, storage, traces or screenshots; no silent fallback or new provider. Preserve Discover provider access via existing link/control until coordinated relocation; one real source of config.
- Schedules: show campaign name and exact draft revision via existing read service; searchable selector when data available, otherwise clearly labelled validated ID fallback (technical values remain inspectable). Human-readable recurrence editor maps exact accepted syntax, timezone and missed policy; show server next/last due, enable/disable and real outcome. Existing run-due path explicit, overlap/missed policy and transactional launch remain server-owned. Unknown values not invented.
- Storage: guided backup path, explicit Backup action, display actual result/hash/schema/size/artifact info where supported. Restore is validation/staging of isolated copy only, explicit confirmation and safe local path, no active replacement, no false success. Error/retry and diagnostics show safe redacted detail only; schedule/worker occurrence history only when exposed by actual API. Keep TCT-024 fixes intact.
- Reference conventional CRM settings and Vercel/Cloudflare admin structure. Technical content accessible but grouped by purpose.

## Write boundary

- `frontend/src/features/operations/**`, `frontend/src/provider-settings/**`, `tests/features/operations/**`, `tests/features/provider-settings/**`, applicable TCT-024 regression tests read/execute. Existing provider/operations read and mutation clients are authority; minimal additive read adapter only if explicitly scoped and approved. Shared shell/provider entry handoff serialized with R-002/R-005 if necessary.
- No changes to backup/restore, scheduling, worker lifecycle, security, qualification or provider execution semantics. No migration, destructive restore, OS command execution, arbitrary paths bypass, live test, new provider or new worker controls without separate authority.

## Acceptance and verification

- [ ] Health renders actual ok/warn/fail/stale/unverified distinctions and timestamps, no fabricated healthy worker or provider; unavailable data and retry handled. Provider settings remain reachable, keys masked, supported tests explicit and safe, errors clear.
- [ ] Create schedule against valid campaign and exact revision; invalid recurrence/timezone/revision rejected; display next/last and missed policy, enable/disable/run-due honor current contracts, no hidden launch or overlap; test TCT-024 remediation regression.
- [ ] Backup success/failure actual returned metadata; staged restore requires explicit confirmation, reports validated isolated copy, never swaps active database; safe path/invalid backup/confirmation failures preserved. No secrets or private data in screenshots.
- [ ] Layout groups technical details progressively, keyboard/accessibility/reduced motion and narrow view, long paths/timezones, error/empty schedules and stopped workers; screenshots each meaningful state and common verification.
- [ ] Existing operations/provider and evaluation remediation checks pass at exact revision; no weakened security or policy, no unapproved side effect.

## Skill routes and recovery

[interface-design](../../.agents/skills/05-ui-ux/interface-design/SKILL.md), [impeccable](../../.agents/skills/02-anti-slop/impeccable/SKILL.md), [better-layout](../../.agents/skills/03-typography-color/better-layout/SKILL.md), [better-ui](../../.agents/skills/05-ui-ux/better-ui/SKILL.md), [better-colors](../../.agents/skills/03-typography-color/better-colors/SKILL.md), [better-accessibility](../../.agents/skills/16-accessibility/better-accessibility/SKILL.md), [better-motion](../../.agents/skills/04-motion/better-motion/SKILL.md), [react-best-practices](../../.agents/skills/06-frontend/react-best-practices/SKILL.md), [tdd](../../.agents/skills/10-testing/tdd/SKILL.md), [playwright](../../.agents/skills/10-testing/playwright/SKILL.md), [web-quality-audit](../../.agents/skills/15-performance/web-quality-audit/SKILL.md), [spec-to-code-compliance](../../.agents/skills/12-code-review/spec-to-code-compliance/SKILL.md), [verification-before-completion](../../.agents/skills/09-engineering/verification-before-completion/SKILL.md). Read exact files and applicable references before the relevant phase. Use the shared contract's recovery loop whenever stuck; reopen the ticket, design/engineering source and actual public contract before changing direction. Log actual skills read and applied. No automatic tool installation or external service use.

## Evidence and handoff

Pending: owner, branch/base, exact tested SHA, source and visual baseline, implementation, tests, visual review, skills/references used and human acceptance. No checks run and no completion claimed. Record PASS/FAIL/BLOCKED/NOT RUN and evidence in the single implementation PR. Use rollback described above and shared contract; DONE (on merge) only after required evidence and acceptance.

## Detailed visual acceptance

- [ ] Read and implement the applicable screen contract, shared layout, state/motion matrix and visual finish gates in [TCT-R-UI-UX-SPEC.md](TCT-R-UI-UX-SPEC.md); attach the required before/after review packet, actual findings and recapture evidence. Record missing checks honestly; visual approval is not implied by a passing build.

## Supplemental skill-derived acceptance

Focused references: [charles-design-laws](../../.agents/skills/05-ui-ux/charles-design-laws/SKILL.md), [charles-design-tips](../../.agents/skills/05-ui-ux/charles-design-tips/SKILL.md), [state-machine](../../.agents/skills/05-ui-ux/state-machine/SKILL.md), [web-design-guidelines](../../.agents/skills/05-ui-ux/web-design-guidelines/SKILL.md), [screen-reader-testing](../../.agents/skills/16-accessibility/screen-reader-testing/SKILL.md), [webapp-testing](../../.agents/skills/10-testing/webapp-testing/SKILL.md). Read the original files when working on the relevant concern; follow [section 8 of the UI/UX specification](TCT-R-UI-UX-SPEC.md#8-supplemental-skill-derived-quality-requirements-catalog-review). Reuse the existing test and review packet, no new PR or framework.

- [ ] Admin forms use persistent labels, actual revision selection, clear timezone/recurrence requirements and inline validation; risky restore is separated from routine backup and confirmation names the staged-only effect. Test reachable health, stale/unverified worker, credential, schedule and backup/restore states via real contract fixtures. Numeric/metadata alignment, long paths, keyboard focus/error announcements and no unsupported controls or optimistic success. Verify no secret exposure.
