# VSPH Lead Intelligence — Product Design

**Version:** 0.3 | **Status:** Discovery-first UX proposal; detailed review pending | **Date:** 2026-12-07

[Index](01_INDEX.md) · [PRD](03_PRD.md) · [Architecture](05_architecture.md) · [Workspace wireframes](16_DISCOVERY_WORKSPACE.md)

## 1. Principle

Dashboard and Discover are primary; the harness is the engine. Borrow Google Maps' category/search/results/contextual detail pattern, not its geography or visual identity. Use [VSPH brand](../DESIGN.md), Inter and compact responsive layout. Conventional React default; [A2UI](17_GENERATIVE_UI.md) optional task-specific presentation.

## 2. Navigation

| Area | Purpose |
| --- | --- |
| Overview | Actual discovery/qualification/review counts, recent results, active runs, health and next actions |
| Discover | Search modes, skill launcher, facets, ranked cards/table, selected lead and adaptive canvas |
| Collections | Saved groups, comparison selections and review queue |
| Campaigns | Reusable target/source/model/budget configuration and explicit launch |
| Research runs | Durable events, status, budget, progress, cancellation and recovery |
| Knowledge | Versioned services, target profiles, rules and skill descriptions |
| Settings | Providers, sources, evaluations, storage, schedules and diagnostics |

Business, audit, opportunity and contact views are contextual tabs of same entities; full-screen evidence routes may support deep linking. Optional chat is contextual, not main navigation. Exact routes, breakpoints and pixel-level design await review.

## 3. Discover interaction

Desktop: compact left nav; full-width search and skill chips; explicit stored lookup/new research mode; facets and sort; result list beside detail/analytics canvas. Select lead without losing query or scroll; tabs Overview, Audit, Evidence, Contacts, History. Close detail returns to contextual summary; multi-select comparison. Mobile: stacked results/detail with back restoring context; filter/chat drawer. No filler charts or mandatory map.

Skill click opens draft, not model calls; selecting result reads stored evidence. Explicit start only after effective scope/source/provider/budget preview. Show real partial results and counts. Save is independent of review. Separate observed health/coverage, fit/score interval, confidence and unknown purchase intent.

## 4. Surface requirements

| Surface | Behavior |
| --- | --- |
| Overview | Reconciled counts under displayed filters, active jobs and actionable errors |
| Discover | Empty/loading/partial/stale/error/blocked states retain previous valid data and indicate scope |
| Detail | Identity and official site status; observation → evidence → inference → fit; safe artifacts, timestamps and uncertainty |
| Review/collection | Approve/reject/defer with notes; request rejection reason; export preview with provenance/contact sensitivity; preserve history |
| Run | Actual counts, status, budgets, events, stop reason; SSE replay/reconcile; cancel confirmation and linked recovery |
| Campaign | Targeting, seed import, approved sources, provider/model, caps, save draft and preflight |
| Settings | Masked keys, explicit connection/model tests, no silent fallback, backup/restore confirmation |
| Assistant | Visible scope, proposed plans/compare, no generated permissions or hidden mutations; close preserves workspace |

## 5. Accessibility and acceptance

Keyboard selection, focus restoration, semantic headings/tables, labeled controls, readable contrast, screen-reader announcements and reduced motion. Unknown not zero; blocked not broken. Safe evidence rendering, no raw HTML or hidden reasoning. Verify narrow screen and full keyboard workflow. Core search, detail, compare/save, review/export and cancel/recovery work with assistant off; test provider failure, invalid surfaces, lost event stream and destructive confirmation. Synthetic data only in design assets. Final visual prototype, usability testing, exact optional scope and A2UI dependency pending. No production or live research authorized.
