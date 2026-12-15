# VSPH Design System

## Color Palette

| Token | Hex | Usage |
|---|---|---|
| `vsph-navy` | `#00255A` | Primary backgrounds, headings, primary buttons |
| `vsph-core-blue` | `#0069C8` | Primary actions, links, hover states, active nav |
| `vsph-light-blue` | `#50C0E8` | Accents, subtle highlights |
| `vsph-grey` | `#F1F2F2` | Page background, muted surfaces |
| `vsph-white` | `#FFFFFF` | Card backgrounds, inverse text |
| `vsph-black` | `#000000` | Body text |

## Semantic Colors

| Status | Hex | Class |
|---|---|---|
| New | `#0069C8` | `bg-vsph-core-blue text-white` |
| Read | `#00255A` | `bg-vsph-navy text-white` |
| Replied | `#7C3AED` | `bg-purple-600 text-white` |
| Archived | `#F1F2F2` | `bg-vsph-grey text-vsph-navy` |
| Pending | `#0069C8` | `bg-vsph-core-blue text-white` |
| Confirmed | `#00255A` | `bg-vsph-navy text-white` |
| Unsubscribed | `#F1F2F2` | `bg-vsph-grey text-vsph-navy` |
| Bounced | `#EF4444` | `bg-red-600 text-white` |
| Draft | `#F1F2F2` | `bg-vsph-grey text-vsph-navy` |
| Sending | `#0069C8` | `bg-vsph-core-blue text-white` |
| Sent | `#00255A` | `bg-vsph-navy text-white` |
| Failed | `#EF4444` | `bg-red-600 text-white` |

## Typography

- **Font**: Inter (sans-serif), Arial fallback
- **Headings**: `vsph-navy`, font-semibold or font-bold
- **Body**: `vsph-navy` / `vsph-navy/60` for secondary
- **Captions**: `text-xs text-vsph-navy/60`

## Spacing

- Page padding: `p-6` (24px)
- Section gap: `space-y-6`
- Card padding: `p-4` or `p-6`
- Grid gap: `gap-4` or `gap-6`

## Layout

- **Sidebar**: `w-64`, `bg-white`, `border-r border-vsph-grey`, hidden on mobile (`md:flex`)
- **Header**: `bg-white`, `border-b border-vsph-grey`, `px-6 py-4`, sticky feel
- **Main**: `flex-1 overflow-y-auto p-6`
- **Page background**: `bg-vsph-grey text-vsph-navy`
- **Page max-width**: None (full width admin)

## Components

### Button (Primary)
`rounded-md bg-vsph-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-vsph-core-blue disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-vsph-core-blue`

### Button (Secondary/Ghost)
`rounded-md border border-vsph-grey bg-white px-3 py-2 text-sm text-vsph-navy hover:bg-vsph-grey disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-vsph-core-blue`

### Button (Danger)
`rounded-md border border-vsph-grey bg-white px-3 py-2 text-xs text-red-600 hover:bg-red-50 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-red-600`

### Input
`rounded-md border border-vsph-grey bg-white px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-vsph-core-blue disabled:opacity-60`

### Select
Same as Input, plus `appearance-none`

### Card
`rounded-md border border-vsph-grey bg-white overflow-hidden` with inner `p-4` or `p-6`

### Badge (Status)
`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold` + semantic color

### Empty State
Centered text, `text-vsph-navy/60`, `py-6`, `text-center`

### Form Label
`text-sm font-medium text-vsph-navy/80 mb-1 block`

### Form Helper
`text-xs text-vsph-navy/60 mt-1`

## Z-Index

- Overlay/modal backdrop: `z-50`
- Modal content: `z-50` (sibling of backdrop)
- Toasts/notifications: `z-60` (not yet implemented)

## Rules

1. No arbitrary colors — use the theme tokens only.
2. No `!important`.
3. All buttons need hover and disabled states.
4. All inputs need focus rings.
5. Cards need subtle borders, never shadows heavier than `shadow-sm`.
6. Modals need a clickable backdrop that closes them.
7. Empty states guide the user to the next action.
8. Primary action buttons use `vsph-navy`, secondary use ghost style.
9. Destructive actions use red text on white, never filled red.
10. Table rows use `divide-y divide-vsph-grey`, never zebra striping.

## Lead Intelligence v0.3 layout extension (proposed)

Preserve supplied brand tokens and typography. Discover uses collapsible compact navigation, sticky search/skill chips and facets, split result/detail layout with contextual canvas; narrow screens use drawer and stacked details with back restoring selection. Lead cards prioritize identity, fit, evidence and review over decorative art. Use visible focus, semantic status text and shared component styles; do not import unrelated outreach states. See [product UX](docs/06_design.md) and [workspace](docs/16_DISCOVERY_WORKSPACE.md). Optional A2UI must use the same tokens and accessibility rules.

## Overview and shared shell — neutral reporting refinement

Owner-approved visual correction for TCT-R-001: neutral primary text `#182230`, secondary `#667085`, divider `#E4E7EC`, quiet surface `#F7F8FA`, active-navigation tint `#EDF4FB`; retain VSPH navy for the primary action and focal business total, core blue for links and measured chart data. Scope these tokens to the workspace shell and Overview; feature-local legacy tokens remain intact. Keep Inter / Arial fallback; no remote font request. 256px desktop sidebar, single top-level title (no duplicate breadcrumb), 32px report inset on desktop, 16px compact inset, 24–28px groups, 14px body, 13px metadata. No fabricated activity in empty state: show true totals and one next action; mount populated reports only when businesses exist. Charts have pointer and keyboard day inspection, no visible range slider. Use reduced-motion-aware feedback on controls; no decorative continuous loops. This is a scoped refinement, not a global redesign of unrelated surfaces.

### Collapsible workspace navigation and centered first use

Owner requested a manually collapsible sidebar: 256px expanded / 72px icon rail on desktop, compact icon-only row on narrow screens. Animate the grid track over 240ms, retain accessible names and focus, store the preference locally with a safe fallback, and disable motion when requested. Center the first-use content in the available report canvas, keeping the real count, one CTA and a compact noninteractive three-stage discovery workflow. No fictional records on the live surface.

### Discovery-led report composition

One all-time business total anchors a 30-day observed-business chart; a secondary attention panel contains pending reviews, a real ranked-list disclosure, and research counts. Evidence coverage and audit attempts are separate compact reports. Recent businesses use domain-only display and snapshot-relative dates with exact UTC metadata. Empty first use uses a geometric discovery/evidence/review diagram and one CTA. Preserve previous data during refresh; failures explicitly identify stale data. Overview header is in document flow to avoid overlaying reports; shared sidebar remains sticky. Capture full-page screenshots from scroll origin. Motion uses bounded CSS feedback and reduced-motion paths, not new libraries. No font asset added; actual Inter availability must be verified locally.

### VSPH vector branding

Use the owner-supplied logo as the source for hand-reconstructed geometric SVG artwork in `frontend/public/branding`. Omit the original small slogan; adapt the original white lettering to VSPH navy for the light sidebar. The expanded state uses the full outlined wordmark and symbol, collapsed state uses the identical symbol only with a separate accessible expansion button; use the symbol as the favicon. No embedded raster, font dependency or external request. Maintain the existing sidebar widths and reduced-motion behavior.

### Icon system and compact branding

Use Tabler Icons v3.41.1 outline geometry for the shared workspace shell and Overview. Local typed subset in `frontend/src/ui/Icon.tsx`; MIT notice in `frontend/public/licenses/tabler-icons.txt`. No icon font, CDN or package installation. Use 24-unit geometry at 20px navigation and 16px inline control sizes, with currentColor and 2-unit source stroke. Keep the user-supplied VSPH vector artwork unchanged; 116px full logo on desktop, 104px narrow, 28px collapsed mark. Keep focusable, labelled sidebar controls and fixed 76px desktop brand region across collapse states. No unrelated feature migrations in this pass.

### Populated Overview — lead intelligence refinement

Operate mode: precise, quiet research ledger. The actual ranked businesses are the product-specific moment, not decorative chrome. The main discovery chart occupies roughly two thirds of the report canvas, with readable integer grid ticks and explicit latest partial-day context. Pending review and research run status sit in a restrained attention surface; a labelled button focuses the visible ranked section. Evidence and period audit reports use a single divided band instead of competing cards. Recent businesses and ranked opportunities sit side by side when the available content width permits; review totals and dispositions are disclosed separately. Header holds the compact fictional-data notice or last live update; no redundant footer or full-width preview banner. Responsive layout follows the report container width and preserves the compact sidebar. Keep keyboard chart inspection, reduced-motion paths, real source limitations, exact dossier and run links, and read-only preview isolation.

## Overview 2.0 — approved design direction

**Purpose:** a precise lead research ledger, not a decorative analytics landing page. Show the decision-relevant records and their evidence. Preserve the VSPH logo, Tabler outline system and existing core brand tokens. This section supersedes earlier Overview-only composition and color refinements; legacy feature surfaces retain their original tokens until their own redesign.

### Tonal and semantic palette

The supplied video methods inform the extension: tonal variations of brand blue, and a 144-degree HSV hue rotation as an exploratory rose accent. Fibonacci saturation/value choices are inspiration, not an accessibility rule. Keep the original six brand colors.

| Token (Overview scope) | Hex | Responsibility |
|---|---|---|
| blue-900 | #00255A | Primary actions, brand emphasis |
| blue-700 | #0054A0 | Strong interaction text |
| blue-500 | #0069C8 | Links, discovery chart, focus |
| blue-300 | #A8CBE9 | Secondary chart/selection detail |
| blue-100 | #E5F0FA | Selected controls and navigation |
| blue-50 | #F2F9FF | Quiet action surface, chart area |
| cyan | #087D9E | Audit series |
| cyan-light | #50C0E8 | Original brand highlight; never small text on white |
| cyan-tint | #E8F7FC | Secondary analytical tint |
| green / tint | #176B50 / #E7F5EE | Captured evidence and positive qualification/approval with explicit text |
| amber / tint | #854A0E / #FFF4E4 | Inconclusive or evidence-gap attention |
| rose / tint | #9B2942 / #FCEEF1 | Failed/rejected state only |
| ink / muted | #182230 / #435C7D | Primary and supporting typography |
| line / surface | #E4E7EC / #F7F8FA | Structural hairlines, neutral surfaces |

70/20/10 neutral/brand/emphasis is a loose visual heuristic, not a ratio to enforce. All status meaning remains textual. White text uses navy/core blue, not light blue. No gradients except the supplied brand artwork, no decorative status colors. Centralize tokens in the workspace shell. Maintain contrast >=4.5:1 for normal text and >=3:1 for essential graphics; validate rendered states. Keep Inter/Arial fallback until a licensed local font is actually available and verified; no external font requests.

### Composition and interaction

- Four compact all-time metrics; one workspace activity chart with 7/30 days and discovery/audit modes. Daily totals and peaks describe observations or attempts, not acquisitions. Mark partial day in label and geometry. No comparisons beyond the 30-day API window.
- Action center routes to available pending and missing-evidence rows or recent failed-run disclosure. Counts are all-workspace, filters bounded; show the available-record count. Operations remains accessible for broader research history.
- One unified table: join ranked opportunities to recent companies by company ID, preserve multiple distinct assessments, append recent unranked companies only once. Unknown evidence is not a negative claim. Search/sort/filter are local, not global. A contextual inline inspector exposes recorded facts and existing dossier navigation; no invented rationale or write action.
- Preserve last snapshot during refresh and state-specific failure, loading and empty views. Hidden /preview supports normal, empty, large, error, loading, partial, stale and long-names; no API traffic or writes. Large is a display-scale fixture, not a populated database load test.
- Motion thesis: chart and table feedback, selection continuity, bounded inspector reveal, coverage transition and existing interruptible sidebar. Reduced motion respected; no continuous decorative effects. Native keyboard chart inspection and controls remain accessible.
- Performance budgets (targets only): p95 warm API <150ms; interaction processing <50ms; INP <200ms; CLS <0.01; near 60fps sidebar; zero preview API/third-party calls; zero unintended horizontal overflow. Measure on actual hardware with real database volumes. No 500x claim.

### Palette contrast verification (sRGB token pairs)

Calculated WCAG relative luminance ratios: navy/white 14.87, core blue/white 5.45, core blue/selected tint 4.72, core blue/pale tint 5.13, muted/pale tint 6.45, cyan/white 4.73, green/green tint 5.74, amber/amber tint 6.47, rose/rose tint 6.68, rose/action surface 7.09, amber/action surface 6.63. Light blue/white 2.09 fails normal text; use the darker cyan outline for the partial audit bar. These are token-pair calculations, not a rendered accessibility audit.

### Filter motion and scroll continuity

The opportunity filter uses a single blue-tinted selection indicator that glides between the measured button bounds (240ms ease-out), including wrapped layouts. The result body receives a short 180ms transition only for changed filters. Preserve a stable, keyboard-focusable table viewport sized from the available unfiltered records (3–8 visible-row target, capped by viewport height), with sticky headers and fixed column widths, so a shorter result set cannot clamp the document scroll position. Only the table's internal vertical scroll resets. Action Center section navigation uses native smooth scrolling; reduced-motion users receive immediate state changes and scrolling. No animation library or continuous effects. Verify at narrow/wide widths, fast repeated selections, keyboard and reduced motion.

The shared typed `GlidingControl` also drives the 7/30-day period, Discovery/Audit metric and All recent/Failed research controls. All use the same 240ms indicator, measured bounds, native pressed-state buttons, fixed pointer targets and reduced-motion fallback. Chart data updates immediately and is not interpolated between different units.

## Discover workspace — R-002 initial implementation

Operate mode; retain the R-001 shell palette and Inter/Arial stack. Stored lookup and recorded research have distinct modes; the existing GlidingControl is shared from ui without changing its indicator geometry or easing. Stored templates only fill the typed text query; size/stage and live research are not supported. Source replay exposes a separate effective-plan confirmation with the recorded request and candidate limits. The result rail uses compact divided rows, selected blue tint, explicit website uncertainty and recorded observation counts. The dossier retains all existing sections and actions; active tab is written to the current URL. The unselected canvas uses only exact scope totals and clearly labelled current-page counts, not fabricated scores or aggregate review data. Ranked opportunities remain separately labelled workspace-wide. Use 1:1.85 split where readable, stacked navigation on narrow screens, bounded scroll on desktop, visible focus and reduced motion. Search refresh retains matching previous results and labels stale failures. No backend or provider expansion, dependency, new icons or external font. Preview isolation and browser verification remain pending; this is a draft implementation, not a new accepted visual baseline.

Discover uses the existing explicit /preview path with view=discover. Fictional summaries/profiles and comparison are provided through read-only inputs to actual Discover, CompanyProfile and CompareTable; no live API calls or session view persistence, no research, settings, review or ranked workspace mounting. Supported scenarios: normal, empty, loading, error, stale, partial, long-names, large. Select a record or supply its preview ID, use search for no-match and checkboxes for comparison. Preview-only dossier sections are Overview, Evidence and History; other tabs show disabled reasons. Preserve the original Overview preview. Runtime isolation is a required browser test, not yet attested.

## Discover 3.0 — Intelligence Workbench refinement (R-002)

Owner approved structural distillation after reviewing the initial local screenshot. Keep the approved R-001 palette, typography, icon system and shared shell. Single visible title in shell; compact persistent stored search and filters; optional search ideas and advanced facets; result rail with lazy workspace-wide ranking, selection-only comparison and one count. Empty database has one actionable state, no duplicate zero statistics. Research and provider settings occupy the right canvas instead of stacking above the results. The explicit stored/research modes remain distinct; stored search never executes research. Research skills and recorded replay mount only when requested. Composer inherits the selected target, displays a named stored business picker, retains ID entry under technical disclosure, hides numeric defaults under Advanced and creates a plan surface only after validation. Confirmed synthetic replay remains explicit; no live source approval. Dossier uses existing source facts and optional current-page audit eligibility; detailed records and all sections remain accessible. Shared gliding indicators drive mode, result view and dossier sections; disabled preview tabs remain disabled. Feedback uses 120ms color/border transitions, fixed geometry and reduced motion. Container-width adaptation stacks list/detail when space is insufficient. No performance/contrast/rendered pass is claimed without measurement.

The dossier Overview loads the existing company-scoped opportunity read and latest review for that specific assessment only after a real company is opened. Missing assessment, failed read, and unavailable review remain distinct. Preview excludes these calls. A review disposition is not a separate saved-state projection. Research retains the pinned company ID and closes back to the invoking control; selection mode preserves result context. 

## Discover 4.0 — compact toolbar

Stored search defaults to one content-width toolbar; filters open a bounded anchored popover with staged apply and reset, sort has its own menu, and active filters are removable. Ranked view hides irrelevant search controls, keeps its outcome selector, and discloses ranking methodology on demand. New research is an explicit action; close restores invoking focus. Provider configuration moves to Operations; Discover may select an existing discovered workspace-default model via the current guarded API only. No live inference or provider calls are triggered by selecting a model. No quota telemetry exists in this contract: show unavailable, not zero. Groq, Gemini, Ollama Cloud, multi-credential routing and real usage accounting remain a separate backend/policy integration. Form width capped at 560px, existing Tabler stroke and R-001 motion tokens retained. No new dependency.

## Design craftsmanship playbook — reference review (2026-12-14)

This is a proposed refinement direction, not an implemented or accepted visual baseline. Owner supplied seven mobile redesign videos (Gmail, Netflix, Facebook, Zara, LinkedIn notifications, Pinterest, Google Calendar). Calendar is byte-identical to the earlier reference. Review used sampled frames approximately four seconds apart, visible UI and partial on-screen captions; audio was not independently transcribed. Observations below describe visible designs, not proven usability improvements or claims about the designer's unobserved intent.

| Reference | Visible design technique | VSPH translation |
|---|---|---|
| Gmail | Promotions separated, time grouping, unread dots, attachment thumbnail and delivery date tile, compact bottom actions | Business identity and actionable evidence signals in rows; source detail in dossier; meaningful grouping only when supported |
| Netflix | Focused trailer experience; compact playback action group; secondary content view with episode thumbnails | Focus the current task, retain context, disclose deeper details without competing primary actions |
| Facebook | Prominent identity, compact metadata, friend faces, grouped composer and content navigation | Persistent company identity, concise metadata, task-oriented actions and dossier navigation |
| Zara | Sale headline, variable product-grid density, readable price/discount, size/stock before add action, detail disclosures | Explicit eligibility and actual qualification/coverage values near the decision; keep repeated business rows consistent for comparison |
| LinkedIn | Meaningful notification header/count, aggregated related signals, chronological sections and compact navigation | Summarize genuinely related evidence and state before listing; chronological history where timestamps exist |
| Pinterest | Pan/zoom canvas, selected-pin overlay with surrounding context, saved-topic clusters | Preserve result context and selection across drill-down; collections where supported. Do not introduce an infinite canvas or implicit clustering in Discover |
| Calendar | Consolidated navigation and view controls, upcoming items, shorter event badges, prominent start/end tiles, related settings groups | Consolidated toolbar, grouped research tasks, validated plan limit tiles and accessible disclosures |

### Operating principles

1. Start with operator intent and actual data, not a template. Identify the primary task, the next decision and the relevant evidence before designing controls.
2. Change representation when it improves comprehension: text for facts, short status labels for state, numbers with units for limits, restrained icons for familiar actions. Do not add decorative metrics or inferred business claims.
3. One semantic home for each piece of information. Remove redundant titles, count repetitions, duplicate close actions and technical copy that adds no decision value. Preserve policy, provenance, failure and uncertainty at the point of decision.
4. Group actions by scope: search/filter/sort; workspace research; selected-company investigation; selection comparison. Preserve explicit labels, keyboard access, focus restoration and sufficient target sizes. Never rely on icon, color, hover or gesture alone.
5. Prefer clear focal points and deliberate hierarchy over uniform boxes. In repeated business results, preserve aligned rows and predictable scan order; do not import editorial grids, floating mobile navigation or infinite exploration simply because they look appealing.
6. Keep search context and selected identity stable when changing detail mode. Opening secondary controls must not displace unrelated regions. Distinguish draft query from submitted scope. Preserve backend-authorized transitions, cancellation semantics, history and explicit confirmation.
7. Use the approved R-001 brand tokens, typography and Tabler subset. Semantic color accompanies text; no invented company logos, randomized colors, external fonts or unrelated dependencies. Existing gliding indicators, short anchored reveals and reduced-motion alternatives remain the motion language.
8. Verify before claiming quality: matched before/after scenarios, keyboard and reduced motion, desktop and narrow viewport, long names, stale/failed/empty results, preview isolation and regression tests. Measure task steps, usable result area and actual overflow/interaction behavior; do not invent audit scores.

### Discover 5.0 proposal (next implementation)

- Consolidate filter and sort icon actions in one visual group, with accessible names, active count and tooltip. Move search suggestions to an anchored search disclosure; expose a clear action and distinguish draft query from applied scope. Keep existing facet semantics, sort, history and staged apply.
- Use one research close action and one task-oriented research entry view. Group Business discovery and Opportunity finder under discovery; Website audit, Contact research and Deep investigation under selected-business investigation. Recorded discovery remains explicit and synthetic; compare remains available through selection and existing planner. No new runtime capabilities.
- When a skill opens, prioritize its name and pinned business target. Keep typed required inputs visible, advanced fields and technical details disclosed on demand. Render plan values only from the actual validated response; numerical limits get weight when useful, with explicit source/model/confirmation and blockers. Never imply live inference.
- Move ranking method into an accessible information control adjacent to the ranked view, retain its methodology and synthetic/non-probability caveat; never show stored-search controls for workspace-wide rankings.
- Make results readable at a glance: deterministic initials where useful, short textual resolution/status labels, concise industry/location and actual evidence counts. Preserve detailed provenance in dossier; avoid fabricated scores and N+1 reads.
- Prefer concise truthful freshness information with the exact timestamp available to keyboard and touch users. Separate no matching results from an empty stored database when the actual response supports the distinction; do not infer an empty database from a filtered result.
- Retain the bounded desktop workbench, narrow layout and existing operations/provider separation. Real provider adapters and quota tracking remain outside this refinement.

## Discover 5.0 — consolidated implementation

Grouped filter/sort icon controls, inline search suggestions with distinct submitted scope, one research close action, task-oriented research groups and focused configuration, numeric plan limits, recognizable business initials and semantic website status, ranking and freshness info popovers. The model selector is plain text with four entries only (Groq GPT-OSS 20B, Llama 3.3 70B; Google Gemini Flash, Gemini Flash-Lite); no settings link, icon, separate arrow or save action. Production entries are disabled until provider integration exists. Preview supports local selection without provider traffic. Overview /preview preserved and Discover reachable via its sidebar; populated Discover uses existing components and explicit read-only preview adapters for ranking, draft validation and business lookup. Recorded execution remains disabled in preview. No new backend permissions or live calls. Runtime verification pending.

Model selector brand marks: OpenAI for GPT-OSS, Meta for Llama, Gemini for both Gemini variants; Groq and Google remain provider group labels. Local 18px SVG images from the pinned Lobe Icons collection with attribution/license in public/licenses. Decorative alt-empty marks; model names remain accessible. Selected model displays the same mark in its trigger. No CDN requests or dependency.

Model dropdown follow-up: one neutral rounded trigger with an integrated downward chevron (rotates while open), model-family SVG and label. Right-align the 280px menu to the trigger, constrain to the scrollbar-excluded viewport, and use consistent absolute anchor coordinates; flip vertically where necessary. Avoid document overflow rather than hiding horizontal scrolling. Reduced motion honored.

## Discover 6.0 — Project OMEGA
Decision-first profile with explicit service relevance, recorded observations, website identity, deterministic next actions, business facts and unresolved questions. Four dossier domains map to existing section IDs; individual history, review and knowledge remain reachable. Source evidence is expandable with human-readable local dates and exact source timestamps retained. Score intervals visualize existing bounds, not conversion probabilities. Contextual actions open typed skill configurations with selected target, no new execution permission. Four-model selector and local assets retained. Compact result rail and shared indicator geometry refined. Production build and rendered acceptance remain required.

## Continuous corner geometry — shared workspace

Rounded rectangular surfaces use native CSS `corner-shape: squircle` as a progressive enhancement across the workspace shell and all feature surfaces. Preserve the existing radius scale, borders, sizing, interaction states and square edges. Browsers without support retain their original circular border-radius rendering. Do not emulate the effect with clipping masks, extra DOM, external assets or new dependencies.

True circles, intentionally capsule-shaped suggestion chips, and rounded quantitative tracks retain `corner-shape: round`. Future semantically circular or capsule controls may opt out using `data-corner-shape="round"`. Pseudo-elements retain their original geometry unless explicitly styled. This is an Apple-inspired superellipse treatment, not an assertion of pixel-identical Apple/Figma curvature; no glass, gradient or shadow redesign is implied.

## Discover — Seamless Toolbar

The persistent Discover toolbar uses the same opaque `--ov-surface` background as the surrounding workspace, with no container border, shadow or blur. This eliminates the appearance of a separate header without exposing scrolling content behind its controls. Preserve existing toolbar insets, responsive wrapping, individual control surfaces, focus states and continuous corner geometry. Other workspace headers are unchanged.

## Discover — Floating result panels

Replace the full-width white result table with a compact left card (340–440 CSS px, responsive to workspace width), with a 16px continuous corner radius and a quiet border. The surrounding workspace remains canvas-colored. Opening a business reveals a separate adjacent dossier card with a 12px gutter; the results rail retains its width and position. The results panel fits its contents up to the available desktop height, then scrolls independently. Use one column at narrow workspace widths and preserve existing keyboard/return navigation, ranking and comparison behavior. No geographic map or new data source is introduced.

## Discover — Dossier reveal and adjustable split

On wide workspaces, the dossier emerges from behind the stationary results card using a fixed overflow viewport, 64px horizontal travel, a 320ms ease-out opening and a 240ms closing transition. The surface translates and fades as a whole; no animated clipping, width reflow, or entrance replay on business switching or resizing. The existing selection state controls visibility; retain outgoing content briefly during exit, make it inert immediately, and cancel cleanup on reopening. The grip fades in near the end of opening. Preview profiles initialize synchronously; production headers use the matching stored summary while full details load, without treating it as verified identity. The 12px gutter contains a keyboard-focusable vertical splitter with a quiet grip. Drag or use Left/Right arrows (Shift for larger steps), Home/End for bounds, or double-click to restore automatic width. Results are constrained to 300–640 CSS px with at least 440px reserved for the dossier; the preferred width is retained within the mounted workspace, not persisted across reloads. Narrow layouts hide the splitter and keep the existing stacked navigation. Reduced motion disables the reveal. No search or data mutations are performed by resizing.
