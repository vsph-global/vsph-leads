# Research Skills — v0.3

**Status:** Proposed; exact contracts and taxonomy require review. [MVP](02_MVP.md) · [Harness](09_HARNESS.md) · [Workspace](16_DISCOVERY_WORKSPACE.md)

## 1. Semantics

A research skill is a trusted versioned application capability. UI chips open a skill draft, not permission to execute. Skill (action), business category (target industry), VSPH service (potential offering) and source/model provider (how information is acquired or inferred) are different axes. No model-generated tools or arbitrary prompts granting permission.

| Proposed skill | Inputs | Result |
| --- | --- | --- |
| Business discovery | Region, industry, source/seed filters, caps | Candidate hints, identity status and provenance |
| Website audit | Resolved company/domain, check scope and profile | Timestamped audit, coverage and evidence |
| Opportunity finder | Targeting, service, approved sources/model/budget | Qualified/rejected/inconclusive records, evidence and fit |
| Contact research | Company, source policy, permitted channel types | Public business channels/roles and uncertainty |
| Deep investigation | Selected company, evidence gap and limits | Additional bounded observations |
| Compare leads | Selected stored entity IDs, criteria | Deterministic comparison; optional budgeted explanation |

The first four map to existing planned research capabilities; deep investigation and comparison are proposed extensions. Do not display unavailable skills as runnable. Competitor/CRM/outreach skills are not in MVP without separate approval.

## 2. Registry and invocation

Logical definition: skill_id, version, label/description, input/output schema references, workflow ID, capability/source/model requirements, allowed tool policy references, default/max limits, evidence requirements, availability reason and supported result view. Store trusted definitions as reviewed configuration/code; exact schema and persistence remain open. An A2UI catalog-derived skill is presentation instruction, not a research skill.

Select → validate inputs → preview effective constraints/provider/source → explicit confirmation → server revalidate → durable campaign/run ID → existing workflow/worker → typed output and provenance. Freeze version and effective configuration. Compare/search stored records is read-only, no run or inference; optional explanation is separately budgeted.

Runtime enforces intersection of skill, campaign, global policy and capabilities. No textual expansion, shell, arbitrary network, silent paid fallback or implicit nested skills. Composition through explicit workflow and aggregate budget/cancellation; no multi-agent orchestration.

## 3. Verification

Test registry/UI consistency, unsupported/unknown versions and inputs, unavailable capability explanation, no execution on preview, same CLI/UI/chat dispatch, denied policy expansion, stale drafts, duplicate starts, cancellation and frozen version. Use synthetic fixtures; preserve M0 gate. No dependency or implementation authorized.
