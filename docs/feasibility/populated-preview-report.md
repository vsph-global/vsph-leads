# Populated preview and interface refinement

## What changed

The `/preview` document now exposes the same four active destinations as the local workspace. All sample records are fictional; the real workspace is not consulted. The preview-specific Content Security Policy also denies network connections in the compiled server document. Real workspace CSP and API behavior remain unchanged.

| Surface | Populated example |
| --- | --- |
| Overview | Six coherent sample businesses, matching audit/review totals, activity and opportunities. Inspection opens the matching fictional business rather than a disconnected mock inspector. |
| Discover | Default fictional saved records and a sample Web results view using existing compact cards, filters, evidence and detail layout; desktop starts with one sample dossier, phone starts with the list. |
| Business detail | Example source observations, history, website checks, public contact fields, investigation evidence/gaps, assessment, and review dispositions. No source opens an external address. |
| Knowledge | Each of four categories has a sample current version, saved draft and previous version. Category switches and disclosure are local. |
| Settings | Sample provider/model catalog, key availability states with no credential, health checks and backup paths. Model search/profile browsing are local. |
| Ask AI | Labeled sample transcript grounded in the same fictional businesses and citations. Sending is disabled. |

Actual search, credential updates, saving, approval, export, backup/restore and provider connection checks are disabled. Preview state is not written to browser storage or the workspace database. Explicit error, loading, empty, partial, long-name and large stress scenarios remain available. The normal six-business snapshot is not the large-number stress fixture.

## Design review applied

These repo-local playbooks were read and applied manually to the rendered existing VSPH interface. The offline engine probe `IMPECCABLE_LAUNCHER_PROBE=1 sh .agents/skills/02-anti-slop/impeccable/scripts/impeccable engine-probe` exited 127 (launcher expects engine version 0.1.27); no engine binary was available and no automatic download was run. No CLI invocation or award claim is implied.

- **Impeccable / Distill / Polish:** Operate mode; preserve the search-first hierarchy and existing design system. Remove the redundant preview route inspector and extra preview marker; make sample navigation coherent. Fix autofocus, compact the scoring values and collapse secondary research planning by default in preview. Retain existing keyboard, reduced-motion and error states.
- **Charles Unslop / Unslop / Anti-UI Slop:** replace generic blank demo states with relevant fictional work (source observations, evidence gaps, review decisions, versions, health status). Keep one coherent fictional dataset and avoid decorative gradients, needless cards, or inflated normal-case metrics.
- **Charles Polish / Unreasonable Craft:** check actual desktop and phone captures and fix the observed orphan toolbar actions, native sort control mismatch and focus theft. Reuse current tokens, avatar/card patterns, restrained motion and progressive squircle treatment instead of introducing a new component system.
- **Hallmark / Taste:** preserve the product's existing VSPH reporting identity: quiet neutral surfaces, navy primary actions, meaningful semantic status, readable task-first evidence. Distinguish sample and live functionality explicitly.

Illustrative data is not evidence of actual lead yield, provider availability, credentials, or model generation quality. Preview is deliberately read-only; use the real workspace to run searches and save or export results.

## Verification

- Production TypeScript and Vite build completed.
- `tests/release/test_populated_preview.py` and `tests/release/test_local_lead_workspace.py`: both passed on the final build. The preview test checks all four destinations at 320, 390, 768 and 1440px, same-document navigation, keyboard/focus and no API/external requests or real workspace changes. The real test verifies the local mocked-provider lead-generation, persistence and spreadsheet workflow.
- `tests/features/knowledge-versioning/test_readonly_preview_browser.py` and `tests/release/test_preview_dossier.py`: passed on the final build; screenshot checks at desktop and phone widths, disabled writes and downloads, no requests and no overflow.
- Overview and Ask AI browser regressions: three passed; real Knowledge and Settings regressions: two passed. Discover populated desktop/mobile and keyboard/reflow checks passed. No actual provider calls were made.
