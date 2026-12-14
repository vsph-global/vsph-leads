# TCT-R-002 — Search and inspect businesses in a map-free Discover workspace

- Milestone / track: TCT-R / Frontend redesign
- Status: OPEN (pending backlog integration and applicable prerequisites)
- Owner: Unassigned
- Blocked by: [TCT-R-001](TCT-R-001-overview-shell.md)
- Suggested parallel partner: Another feature-local TCT-R slice after R-001, subject to overlap check
- Shared-file writer: Feature-local; serialize route/context integration only if needed

Read [redesign contract](TCT-R-REDESIGN-CONTRACT.md), [workflow](README.md), [parallel rules](PARALLEL.md), [DESIGN](../../DESIGN.md), [ENGINEERING](../../ENGINEERING.md) and [AGENTS](../../AGENTS.md). These are binding; ticket-specific criteria add to the shared verification gate.

## Outcome

An operator can search stored businesses or configure a new permitted discovery request, inspect results in a Google Maps-inspired list/detail workspace without a map, and investigate a selected business with evidence intact.

## Design and user stories

- Sticky search bar, explicit Stored intelligence / New research modes, clear query and search action, horizontal scroll/wrap category-template chips (early-stage startups, software firms, dental clinics, small businesses; optional other supported presets), filters/sort and actual result count. Presets are target templates, not trusted research skills; map only supported typed inputs, show unknown/unsupported and do not silently approximate category, location or stage. Preserve existing skill launcher for discovery, audit, opportunity, contacts, deep investigation, compare, with capability-based availability.
- Left result rail (proposed ~one third of available content, adjust for minimum readable width); independent scroll, selected state, names/identity, location/industry if known, website resolution, supported opportunity and interval/coverage, review/save state. No fictitious lead logos or geographic map. Right canvas before selection summarizes scoped result set, after selection shows dossier and existing tabs Overview, Audit, Evidence, Contacts, History, Investigation, Opportunity, Review. Compare mode uses common scope and truthful missing values; keep existing export/review/collection behavior.
- Preserve search, filters, pagination, selection, tab and scroll on close/back, deep link and comparison; stale/partial/failed results distinguish scope; narrow stacks list and detail with back restoring context. Header Ask AI becomes global in R-005; expose typed current selection/query context seam without hidden model calls.
- Template or AI draft → typed inputs → effective source/model/budget preview → explicit confirmation → existing permitted runtime → real recorded results. Stored lookup never acquires new records. Baseline is recorded synthetic source only; no live dental/startup discovery claim, no arbitrary query sent as an unsupported fixture name. Show capability/disabled reason, keep replay and fixture options honest. Do not broaden approved sources.

## Write boundary

- `frontend/src/discovery/**`, `frontend/src/search-compare/**`, `frontend/src/company-profile/**`, `frontend/src/skill-draft/**`, contextual components in audit/contact/qualification/review-export/review-collections only if essential to preserve dossier styling and interaction; explicitly coordinate any overlap.
- Existing API clients and feature tests under `tests/features/{discovery,search-compare,company-profile,skill-draft,qualification,review-collections,review-export}/**` as applicable. Read-only contracts by default, no scoring or source adapter changes. Keep provider settings reachable; R-006 owns redesign of provider settings.
- No mapping library, geocoding, autonomous discovery, hidden research execution, new business source, generated evidence or fabricated ranking. No redesign of campaign form.

## Acceptance and verification

- [ ] Stored search actual results, pagination, filters, keyboard selection, clear/no-match/error and retry work without any discovery/model call; data scope and count match known fixture.
- [ ] Templates populate only valid typed draft values; unsupported category or provider clearly blocked; switching modes preserves prior results; preview does not launch; explicit confirmation and existing runtime rules preserved.
- [ ] Selecting result/closing detail/back/refresh/deep link maintains correct IDs, query, filters, scroll and focus. All existing dossier tabs, source/score intervals, unknowns, reviews, compare and safe export still functional; no map.
- [ ] Test partial, stale, blocked, cancelled and failed runs without lost valid data or fake progress; verify no cross-company evidence, unknown not zero, saved vs approved independent.
- [ ] Desktop split and narrow stacked layouts, long business names, filter overflow, keyboard and reduced motion verified; screenshots empty/populated/detail/compare/error; common gate and affected regression suite.

## Skill routes and recovery

[interface-design](../../.agents/skills/05-ui-ux/interface-design/SKILL.md), [anti-ui-slop](../../.agents/skills/02-anti-slop/anti-ui-slop/SKILL.md), [better-layout](../../.agents/skills/03-typography-color/better-layout/SKILL.md), [better-ui](../../.agents/skills/05-ui-ux/better-ui/SKILL.md), [better-typography](../../.agents/skills/03-typography-color/better-typography/SKILL.md), [better-motion](../../.agents/skills/04-motion/better-motion/SKILL.md), [emil-design-eng](../../.agents/skills/04-motion/emil-design-eng/SKILL.md), [animation-performance](../../.agents/skills/04-motion/animation-performance/SKILL.md), [better-accessibility](../../.agents/skills/16-accessibility/better-accessibility/SKILL.md), [react-state-management](../../.agents/skills/06-frontend/react-state-management/SKILL.md), [composition-patterns](../../.agents/skills/06-frontend/composition-patterns/SKILL.md), [e2e-testing-patterns](../../.agents/skills/10-testing/e2e-testing-patterns/SKILL.md), [playwright](../../.agents/skills/10-testing/playwright/SKILL.md), [verification-before-completion](../../.agents/skills/09-engineering/verification-before-completion/SKILL.md). Read exact files and applicable references before the relevant phase. Use the shared contract's recovery loop whenever stuck; reopen the ticket, design/engineering source and actual public contract before changing direction. Log actual skills read and applied. No automatic tool installation or external service use.

## Evidence and handoff

Pending: owner, branch/base, exact tested SHA, source and visual baseline, implementation, tests, visual review, skills/references used and human acceptance. No checks run and no completion claimed. Record PASS/FAIL/BLOCKED/NOT RUN and evidence in the single implementation PR. Use rollback described above and shared contract; DONE (on merge) only after required evidence and acceptance.

## Detailed visual acceptance

- [ ] Read and implement the applicable screen contract, shared layout, state/motion matrix and visual finish gates in [TCT-R-UI-UX-SPEC.md](TCT-R-UI-UX-SPEC.md); attach the required before/after review packet, actual findings and recapture evidence. Record missing checks honestly; visual approval is not implied by a passing build.

## Supplemental skill-derived acceptance

Focused references: [charles-design-laws](../../.agents/skills/05-ui-ux/charles-design-laws/SKILL.md), [charles-design-tips](../../.agents/skills/05-ui-ux/charles-design-tips/SKILL.md), [state-machine](../../.agents/skills/05-ui-ux/state-machine/SKILL.md), [narrow-react-prop-types](../../.agents/skills/06-frontend/narrow-react-prop-types/SKILL.md), [charles-ux-animation](../../.agents/skills/04-motion/charles-ux-animation/SKILL.md), [webapp-testing](../../.agents/skills/10-testing/webapp-testing/SKILL.md), [web-design-guidelines](../../.agents/skills/05-ui-ux/web-design-guidelines/SKILL.md), [screen-reader-testing](../../.agents/skills/16-accessibility/screen-reader-testing/SKILL.md), [ui-radar](../../.agents/skills/05-ui-ux/ui-radar/SKILL.md). Read the original files when working on the relevant concern; follow [section 8 of the UI/UX specification](TCT-R-UI-UX-SPEC.md#8-supplemental-skill-derived-quality-requirements-catalog-review). Reuse the existing test and review packet, no new PR or framework.

- [ ] Enumerate reachable list and dossier states from live contracts; capture stable pending, no match, populated, stale/partial, blocked and compare states with product-shaped fixtures where supported. Demonstrate recognition over recall (selected identity, filters, scope, back restores focus/scroll), accessible result selection and tabs, real links/evidence, fast interruptible detail reveal; no unlabelled icon actions or phantom callbacks. Inspect focused reference only if a layout decision remains open.

### Initial connector implementation — 2026-12-14

Branch: `tct/TCT-R-002-discover-workspace`; base `d4d2f19b9c846c5700d4f23c645725f3539901de`. Upstream and fork main identical; PR #37 merged, no open upstream PR or matching branch found before creation. Recovered R-001 decisions from merged DESIGN.md, implementation and ticket, not full conversation transcript. Implemented feature-local split layout, gliding mode control extracted unchanged from Overview, truthful scope summary, stored-query templates, explicit recorded replay preview, retained existing dossier/compare/settings/skill actions, and URL section persistence. Search summary DTO lacks score intervals, saved state and review dispositions; no invented values. Preview, complete history/filter restoration, rendered audits, full skill/reference reading, browser and regression verification remain pending. Catalog and requested entrypoints retrieved; reviewed excerpts of design, motion, accessibility, state and testing guidance, plus craft-floor and relevant R-001 docs. No external skill scripts or installations. PASS: baseline and source inspection only. NOT RUN: TypeScript/build, pytest, browser/AT/performance checks and independent review. Keep OPEN; no acceptance claim or deployment.

Follow-up: added isolated `/preview?view=discover&scenario=normal` (also empty/loading/error/stale/partial/long-names/large) through real components, fictional data and disabled research/settings/mutation sections; original Overview preview preserved. Updated existing recorded-discovery Playwright flow for explicit confirmation and added preview network/overflow assertions. Tests NOT RUN. Preview deliberately does not simulate operational research progress or mutation states; use real synthetic runtime tests for these. Connector environment cannot resolve github.com from the local container; no full checkout/build/browser execution here.

Follow-up continuity: filters now use per-history-entry state (validated existing filter schema; session fallback retained), filter changes create history entries, and list return restores recorded rail position as well as document focus/scroll. Dossier section switches no longer remount the same company on a section-only parent render. Added back/forward filter assertions and adjusted existing campaign entry test for explicit New research mode. All runtime checks NOT RUN; human acceptance remains pending.

Final source-review follow-up: preserve the legacy navigation return shape when no rail position is supplied; add independent rail restoration regression coverage; update the production skill-draft browser journey for explicit mode switching; keep desktop rail height stable across result counts. Prior implementation commits: `58e704dccad86541d09739e2a7852304184c4b7e`, `71e905c2b5ef5f03d3f7e87a4aa5fb51db4f0213`, `ab364ba994c69a57d9f84c43afaf4e55b760371b`. These are source changes, not executed test evidence. Exact final head is recorded in the branch/PR. Acceptance remains open.

### Discover 3.0 refinement — owner-approved direction

Owner supplied local screenshot and approved the Distill/Unslop/UI-UX Pro Max refinement plan. Workbench moves research and settings into contextual detail, collapses advanced inputs, replaces recording list with selector, adds named stored-business picker and defers closed research/ranking reads. Keeps backend plan validation and explicit replay confirmation. Dossier uses scoped evidence and existing eligibility (no invented score or saved state). Source changes only; browser and full verification pending. 

Follow-up: decision-oriented dossier reads scoped assessment and review through existing clients, validates company/assessment identity, displays real score interval and coverage with synthetic limitation; no N+1 rail enrichment. Added browser assertions for fixed rail top across research toggle, hidden empty plan, named target inheritance, recording selector and hidden zero-selection compare. No full runtime verification: connector can fetch/push, container git ls-remote fails DNS for github.com. No deployment or scope expansion. 

### Discover 4.0 compact refinement

Owner approved the screenshot-based compact toolbar and provider separation. Implemented anchored filters/sort/suggestions, single research action, scoped ranking, constrained composer and relocation of existing provider management to Operations. Model control uses only current supported discovered models and explicit workspace default selection; no quota data is invented. Groq/Gemini/Ollama Cloud adapters, credential pool, quota and free-only policy remain separate work, not enabled by this ticket. No runtime verification claimed.

Follow-up: viewport-clamped anchored popovers, Escape and outside dismissal, explicit staged filter apply and no-op suppression, desktop bounded workspace, and browser assertions for filter isolation, ranked toolbar scoping, operations relocation, and model-status reads without inference. Existing source replay and research-confirmation tests updated to the new close action. Tests added/updated but not executed in this connector environment.

### Discover 5.0 reference review (design only)

Owner supplied six additional redesigns and a duplicate Calendar reference. Reviewed sampled visuals and visible captions; audio not independently transcribed. Consolidated reference-derived techniques and their product-specific limits in DESIGN.md under Design craftsmanship playbook. Next proposed implementation groups search controls and research tasks, introduces a single close action, distills ranking methodology into an accessible info control, improves business identity/status hierarchy and validated plan values. No application code, backend contracts or runtime permissions changed; implementation and rendered verification remain pending.

### Discover 5.0 implementation

Consolidated seven-reference playbook and owner-approved model selector. Model choices restricted to the four named entries; production selection awaits Groq/Google backend support. Preview model switching, ranked assessments, grouped research drafts, business lookup and local plan validation added; real execution remains disabled. Added Discover navigation from /preview without replacing Overview. Source changes only; build and browser verification outstanding.

Follow-up: scoped business identity styling, preserved research drafts between task selection, preview-only opportunity detail using the existing assessment renderer, expanded evidence records, and regression assertions for all four named model entries, local model switching, research plan interaction and ranking. Production Groq/Google integration remains unavailable; no request sent from these choices. Full checkout remains blocked by GitHub DNS; tests not executed.

Model dropdown screenshot follow-up: integrated chevron and neutral rounded button; shared popover placement now uses document client dimensions, border-box sizing and actual anchor origin. Added desktop/mobile bounds, overflow and Escape/focus browser assertions. Rendered verification pending.

### OMEGA implementation
Decision canvas, grouped navigation, evidence inspector, range display, contextual research, rail refinement and shared indicator placement implemented. Future live providers, automation, value-of-information and commercial feedback deferred. Verification pending; no merge or deployment.

OMEGA follow-up: preview Research domain now exposes real skill configuration but never mounts API-dependent audit/contact/investigation sections; empty opportunity states remain inspectable. Contextual research intent is consumed once, validated plans are invalidated when hidden, and preview evidence/identity is grounded in existing records. Added browser assertions for intelligence snapshot, next action, expandable provenance and inherited research target. Full suite has not run.
