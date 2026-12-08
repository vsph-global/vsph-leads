# Research-draft v1 — TCT-008 handoff

Preview-only contract. This feature does not acquire records, perform audits, infer, create jobs or campaigns, change company data, or authorize any real request. Existing recorded discovery remains an independent operator-confirmed workflow.

## Public interfaces

- GET /api/research-skills returns reviewed skill definitions (v1), including typed fields, defaults, supported options, ranges, required capabilities, policy references and evidence requirements.
- POST /api/research-skills/preview accepts DraftRequest with schema_version, skill_id, skill_version and bounded typed inputs. The request does not accept policy, availability, execution, provider credentials or max-limit overrides. Uses existing application Host/Origin/CSRF middleware.
- Well-shaped requests receive PlanPreview (HTTP 200), including semantic validation errors when invalid. Malformed envelopes receive HTTP 422 through existing API handling.
- Effective input is null when invalid. When valid, it is normalized and includes the applied defaults. Source selection and recorded caps are derived from the actual source contract; the company target is derived from the existing stored identity read seam.
- A proposed cap is not an authorized budget. Both authorized_external_requests and authorized_model_calls are zero. execution_eligible is always false. Model choices describe intent only. Website hints are unverified. Deep investigation and comparison are capability previews rather than implemented research workflows.

## Contract fixtures for TCT-011

See tests/features/skill-draft/fixtures/research-draft-v1.json for the complete v1 request/response examples (valid recorded, invalid policy, valid unavailable opportunity). Both Python feature-router and TypeScript client-contract tests consume the fixtures. The future service should validate DraftRequest against the trusted registry and independently resolve capabilities, policies, target identity and limits in the server immediately before run creation. Freeze the validated skill version/effective inputs and server-approved policy/capability state with that run. Do not accept a client-supplied PlanPreview as authority, do not silently substitute providers, and do not route a preview into the existing replay endpoint. Actual dispatch/budget/reservations/cancellation/run persistence belong to TCT-011 or later.

## Serialized production integration (pending)

Feature-local code follows the current flat package structure: src/vsph_leads/skill_draft, frontend/src/skill-draft and tests/features/skill-draft. TCT-007 owns the shared-write slot. No shared code has been edited by this branch yet.

After coordinator releases the slot and upstream is synchronized, add only:
1. In src/vsph_leads/app.py, import the feature router as skill_draft_router and call app.include_router(skill_draft_router) before the static mount.
2. In frontend/src/discovery/Discover.tsx, import SkillLauncher from ../skill-draft/SkillLauncher and render <SkillLauncher companyId={companyId}/> between the stored-search section and the existing RecordedDiscovery component. Retain the other agent's additions and the existing navigation state.
3. Run the focused tests, full applicable regression, locked frontend build and browser checks. The production regression module skips explicitly only until registration (browser also needs built frontend). Inspect the actual generated screenshots and review the combined diff.

No new manifests, database migrations, global styles, assistant, A2UI or run engine. No separate integration PR. Review/acceptance remains pending.
