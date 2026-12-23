# Shared workspace interface refinement

## Scope and method

This pass follows the populated-preview release. The fictional records made it possible to inspect useful, realistic states rather than optimize empty screens. The changes below apply to shared **real and preview** components. They do not change the provider request path, database, qualification logic, search verification, export contents, or data-source isolation. Preview remains read-only and isolated.

The design target is the existing VSPH operator workspace (`DESIGN.md`): legible navy and neutral surfaces, visible main actions, semantic state, compact factual records, and restrained motion. Before/after browser screenshots and working controls were inspected at desktop and phone widths; intermediate-width and keyboard checks were also included.

## Skills used and concrete findings

All named repo-local skill instructions under `.agents/skills/02-anti-slop/` were read and applied manually. The Impeccable launcher was checked offline with:

```sh
IMPECCABLE_LAUNCHER_PROBE=1 sh .agents/skills/02-anti-slop/impeccable/scripts/impeccable engine-probe
```

The check exited 127: engine version 0.1.27 was expected but unavailable. No engine download, automatic CLI pass, or numeric quality score is claimed. The exact separate Interface Craft skill referenced by Charles was not present; the available Interface Design and Emil Design Engineering guidance was read as related guidance, not a claim that Interface Craft itself ran. The Impeccable `reference/operate.md`, `distill.md`, `polish.md`, `adapt.md` and `craft-floor.md` playbooks were applied alongside the existing design system.

| Skill | Observed problem and applied remedy |
| --- | --- |
| Impeccable (Operate) | The dashboard had an invisible zero-width score interval and a sparse activity series occupying little of its scale. Exact scores now have a point marker, and small integer counts use corresponding axis ticks. Mobile business rows retain outcome and score. |
| Impeccable Distill | Research planning and technical provenance competed with actual dossier evidence. Planning starts closed; source and observed facts come first, with every technical field still available. Knowledge scoring weights form a compact shared grid. Settings key/model actions and assistant suggestions are grouped without removing capabilities. |
| Impeccable Polish | Live and saved search controls have consistent heights and sort styling. Compact result cards contain long source hosts while retaining full titles and URLs. Export scope, file, order and contacts are explicit. Evidence links now share a blue keyboard focus indicator. |
| Charles Polish | Shared provider actions are aligned, Replace/Remove are grouped, Disconnect is a tertiary action, and Save model/Test connection are clearly separated actions in one row. Review dates are legible and retain exact timestamps. |
| Charles Unreasonable Craft | The exact interval at range endpoints, sparse chart axis, narrow toolbar alignment, native control styling, focus restoration on key replacement, mobile drawer focus and long source labels received explicit attention. |
| Charles Unslop | Flatten repetitive assistant suggestion boxes and review cards; remove duplicate provider introductory copy and the decorative saved-profile accent border. Keep functional controls, truthful states and actionable feedback. |
| Hallmark | Preserve the VSPH reporting/instrument identity instead of replacing it with a generic design theme; emphasize the meaningful business record and usable evidence. |
| Anti-UI Slop | Avoid nested generic cards and default-native controls that diverge from the product, retain a clear task hierarchy and make the selected/shown scope visible before export. No decorative metric inflation, new marketing layout or fake progress. |
| Taste Skill | Use existing typography, semantic statuses, spacing and blue/navy actions, not ornamental effects; present the actual information in prioritized, responsive groups. |
| Unslop | Keep labels short and specific, source links and keyboard interactions genuine, with no invented data, generic assistant suggestions or hidden destructive action. |

## Verification

- Production TypeScript and Vite build passed. Existing vendor directive and bundle-size advisory warnings are unchanged in nature.
- Browser verification uses the locally compiled workspace and deterministic fixtures only; no real provider or paid calls were made.
- Initial shared refinement build: `tests/release/test_local_lead_workspace.py`, `tests/release/test_populated_preview.py`, and `tests/release/test_workspace_quality.py` passed (3 tests). This includes the real BYOK/search/save/CSV/XLSX workflow, visible keyboard focus on source links, preview request isolation, and the responsive semantic matrix.
- Discover real live and stored browser paths and populated 390/1440px fixture cases: four passed. Overview and Ask AI real and populated paths: three passed. Knowledge/Settings real forms, model selection, preview and toast/navigation checks: six passed. Client export tests: seven passed, including 50 source-backed rows.
- Browser screenshots confirmed the score markers, chart scale, compact search and selection scope, source-first dossier, and shared Knowledge grid. Two additional alignment issues visible in phone screenshots were corrected: equal-height provider action buttons and compact radio/checkbox placement beside their labels in the export form.
- Final CSS-adjusted production build passed. Focused real provider switching and populated Knowledge/Settings tests passed (2/2), including equal-height 44px action buttons and no overflow; real review and export download browser tests passed with aligned narrow checkbox/radio controls, exact downloaded contents, and preserved form actions. No feature or data behavior was replaced by the preview.

## Follow-up: Settings redesign from operator feedback

The prior wide Settings panels still exposed too much at-rest information. The configured workspace now starts with a 1040px maximum-width, left-aligned summary, with the active provider, exact selected model, key availability, one connection-test status and compact Edit/Test actions. Key and model editing are inline and intentionally opened; first-time setup stays visible until the model has been saved. Provider catalog/manual model ID, profile switching, credential replacement/removal, disconnect and advanced tool settings retain their real actions. Editing inputs are capped at 540px on desktop. Default system health shows the database and AI provider status; optional recorded-worker information and diagnostic values are disclosed separately. Backup and restore are closed until needed, with existing safe validate-only restore semantics unchanged.

This follow-up used the repo's Frontend Design, Impeccable Operate/Distill/Polish/Craft-floor and existing VSPH design tokens manually. The actual compiled configured summary was inspected at 1900×1436, 1440×900 and 390×844. At 1900px the default content ends around 500px down the page rather than keeping the entire original tall editor and backup form visible. On phone it fits in one readable screen. The first compiled redesign passed the central local live-search/save/export, populated preview and health/backup disclosure tests (4/4) plus the focused Ollama, settings health, toast and read-only preview tests. The original provider/browser tests were adapted to reflect the deliberate editor disclosure; no actual provider requests or real keys were used in the exercises.

Final build and targeted verification: 3/3 central core/health checks and 2/2 final provider-switching/catalog/preview checks passed, including the 540px desktop form cap and mobile action geometry. No actual provider calls. The legacy recorded source-disclosure test selector correction also passed on the previous shared build.
