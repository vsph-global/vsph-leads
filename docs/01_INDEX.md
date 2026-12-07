# VSPH Lead Intelligence — Documentation Index

**Status:** Discovery-first planning draft (v0.3)  
**Date:** 2026-12-07  
**Project:** vsph-leads

## 1. Purpose

VSPH Lead Intelligence is a standalone, local-first business research application with a discovery-first workspace and an embedded bounded agent harness. Its initial commercial focus is finding small and medium businesses with missing, outdated or ineffective websites and producing evidence-backed opportunities for VSPH's web solutions. The project is not a CRM, mass-mailing system or general-purpose autonomous computer agent.

This documentation preserves the planning conversations in an implementation-oriented form. It is the starting context for contributors and future AI-assisted engineering sessions. No application code is claimed to exist merely because a design is described here.

## 2. Reading order

| File | Purpose | Status |
| --- | --- | --- |
| [01_INDEX.md](01_INDEX.md) | Navigation, project context, decisions and unresolved questions | Baseline |
| [02_MVP.md](02_MVP.md) | Release scope, workflows, milestones, acceptance and exclusions | Proposed |
| [03_PRD.md](03_PRD.md) | Product requirements, business policy and success metrics | Round 01 baseline; defaults provisional |
| [04_TRD.md](04_TRD.md) | Technical contracts, requirements, data, security, tests and operations | Technical draft expanded; review pending |
| [05_architecture.md](05_architecture.md) | Architecture, subsystem boundaries, runtime and trade-offs | Proposed |
| [06_design.md](06_design.md) | Frontend information architecture, screen and interaction requirements | Draft UX specification; visual design pending |
| [07_DISCOVERY.md](07_DISCOVERY.md) | Source policy, discovery, identity, contact research and crawling | Draft |
| [08_WEBSITE_AUDIT.md](08_WEBSITE_AUDIT.md) | Check catalog, audit protocol and commercial mapping | Draft |
| [09_HARNESS.md](09_HARNESS.md) | Runtime state, tools, budgets, provider contracts and recovery | Draft |
| [10_DATA.md](10_DATA.md) | Entity model, evidence, scoring, exports and retention | Draft |
| [11_EVALUATION.md](11_EVALUATION.md) | Baseline comparisons, fixtures, metrics and quality gates | Draft |
| [12_SECURITY.md](12_SECURITY.md) | Threat model, privacy, source permissions and verification | Draft |
| [13_OPERATIONS.md](13_OPERATIONS.md) | Local launch, scheduling, resource profiles, backup and recovery | Draft |
| [14_DECISIONS.md](14_DECISIONS.md) | Decision register, alternatives and unresolved questions | Draft |
| [15_SKILLS.md](15_SKILLS.md) | Research skill registry and invocation | Proposed |
| [16_DISCOVERY_WORKSPACE.md](16_DISCOVERY_WORKSPACE.md) | Search, skills, results and contextual detail wireframes | Proposed |
| [17_GENERATIVE_UI.md](17_GENERATIVE_UI.md) | Optional A2UI integration and feasibility | Proposed |
| [18_CONVERSATION.md](18_CONVERSATION.md) | Optional contextual assistant | Proposed |
| [M0_FEASIBILITY.md](M0_FEASIBILITY.md) | Preserved fixture contract and outstanding gates | Existing evidence; pending gate |

The MVP defines what ships first; the PRD defines what the product should do and why; the TRD translates requirements into technical constraints; architecture explains how components cooperate. The design file defines proposed interface and interaction requirements; uses the supplied brand baseline and proposed workspace wireframes; detailed visual approval remains pending. Cross-reference instead of duplicating contradictory requirements.

## 3. Project context and decision status

- **Confirmed direction:** independent from VSPH CRM; local execution; internet-based lead and opportunity discovery for VSPH; website modernization and missing/poor digital presence as the first business use case; OpenAI/GPT API keys supplied by users and locally installed Ollama models as the only initial model providers.
- **Proposed architecture:** local web UI, Python modular monolith, independent research worker and CLI, a minimal custom bounded agent runtime, deterministic discovery/audit/qualification around adaptive company research, SQLite and local artifacts.
- **Proposed scope:** public business contact research, evidence provenance, audit findings, ranked opportunities, human review, exports, manual and scheduled research. Continuous mode is deferred until reliability is demonstrated.
- **Proposed defaults:** business development team as users, single-user instance, configurable geography/industry/company size, SME priority, 20 qualified opportunities as a pilot target (not a guarantee), free-by-default operation with optional explicitly funded APIs.
- **Proposed delivery:** Windows-first development, browser interface on localhost, static frontend served by backend for distribution, optional future desktop wrapper.
- **Not decided:** exact sources/search provider, approved VSPH service mapping and exclusion policy, final scoring weights and cutoffs, provider/model benchmarks, resource limits, retention and legal review, final UX, scheduling details and packaging. Do not treat illustrative examples as production policy.

## 4. Repository workflow

- Canonical upstream: https://github.com/vsph-global/vsph-leads
- Contributor fork / origin: https://github.com/ThunderKhan/vsph-leads
- Baseline branch: main. Keep upstream integration reviewable; do not force-push or merge into the organization repository without authorization.
- Example local setup (after cloning the fork):

```powershell
git clone https://github.com/ThunderKhan/vsph-leads.git
cd vsph-leads
git remote add upstream https://github.com/vsph-global/vsph-leads.git
git remote -v
git fetch upstream
git switch main
git merge --ff-only upstream/main
```

Use the remote-add command only if upstream does not already exist. If branches diverge, inspect and reconcile through normal Git workflows rather than forcing a reset. GitHub remote changes do not configure a developer's local Git remotes.

## 5. Planning rounds and next actions

1. Round 01 — business objectives: proposed baseline captured in the PRD; business owner still needs to validate targeting and service fit.
2. Round 02 — technical architecture: select source adapters, benchmark search and model feasibility, define resource and security constraints, decide exact interfaces and evaluation fixtures.
3. Round 03 — discovery-first redesign: dashboard, direct search, skill launcher, results, contextual detail, optional chat and proposed A2UI; review detailed UX and feasibility.
4. Implementation sequencing: the [TCT backlog](tickets/README.md) defines vertical slices and actual blockers; [parallel execution](tickets/PARALLEL.md) guides two-developer work. No production until M0 gate; no implementation or claims asserted by this planning PR.

## 6. Reference reading

These are architectural references, not selected dependencies or proof of production suitability:

- [Anthropic — Building Effective Agents](https://www.anthropic.com/research/building-effective-agents): workflow vs agent, composable patterns and bounded autonomy.
- [Anthropic — Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents): persistent progress and incremental work.
- [OpenAI Agents SDK](https://github.com/openai/openai-agents-python): model/tool loop, guardrails, sessions, tracing.
- [Local Deep Researcher](https://github.com/langchain-ai/local-deep-researcher): search, summarize, reflect and repeat within a limit.
- [GPT Researcher](https://github.com/assafelovic/gpt-researcher): research decomposition and parallel retrieval.
- [Meta-Harness](https://github.com/Calvinky-Lee/Meta-Harness): evaluation, traces and optimization as a separate outer research direction; not a requirement to implement self-improvement.
- [VSPH public website](https://vsph.in/): service context; previously observed launch page is limited and the full offering requires owner confirmation.

## 7. Documentation maintenance

Mark requirements as confirmed, proposed, deferred or open. Update this index when new documents are added. Record why important decisions change, what evidence supports them and which requirements/tests are affected. Keep real lead records, API keys, confidential service details, private notes and operational databases out of this public repository. Examples must be synthetic. No production-readiness claim without passing acceptance tests.


## 8. Expanded draft navigation

For the detailed technical and product design, use documents 06–18. The numerical limits, score ranges, fixtures and UX defaults are recommendations only. [Decision register](14_DECISIONS.md) is the central status reference. Where a focused v0.3 document elaborates an earlier example, the more specific draft governs the proposed contract, not an approved production setting. Implementation sequencing is proposed in the tracker; timeline remains open.

## 9. Engineering governance and collaboration

- [Root START.md](../START.md): one-file agent session bootstrap, context discovery and authorization gates.
- [Root AGENTS.md](../AGENTS.md): standing agent instructions and task-specific routing.
- [Root ENGINEERING.md](../ENGINEERING.md): human and agent engineering standards, verification and safety.
- [Root STATE.md](../STATE.md): milestone context, blockers and next authorized action.
- [Root DESIGN.md](../DESIGN.md): supplied VSPH visual design system, required for frontend and UI tasks alongside [product UX](06_design.md).
- [Domain glossary](GLOSSARY.md): shared domain vocabulary.
- [Agent infrastructure guide](AGENT_INFRASTRUCTURE.md): reference provenance and future .agents import checklist.
- [TCT tracker](tickets/README.md), [parallel rules](tickets/PARALLEL.md), [template](tickets/TEMPLATE.md): one PR per vertical slice, no mandatory pre-claim.
- [PR template](../.github/pull_request_template.md): review and verification evidence.

The prior LEADS system is retired and replaced by TCT. Historical evidence and fixture interchange remain accessible from [M0 feasibility](M0_FEASIBILITY.md).
