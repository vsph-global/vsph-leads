# VSPH Lead Intelligence — Product Requirements Document (PRD)

**Version:** 0.3 | **Status:** Discovery-first planning draft; detailed contracts pending review | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [MVP](02_MVP.md) · [TRD](04_TRD.md)

## 1. Background, vision and problem

VSPH provides web and software solutions. The initial business strategy supplied by the project owner is to identify businesses, particularly smaller businesses, whose websites are outdated, ineffective or missing, and present meaningful opportunities to improve their online presence. Manual prospect research can be repetitive, inconsistent and difficult to audit. Generic lists of domains and emails do not explain why a company may benefit from VSPH.

The product should automate evidence-driven research while preserving human judgment. It must discover not merely companies, but explainable potential commercial opportunities. VSPH's public site (https://vsph.in/) was previously observed displaying limited launch-page service information: web, custom software, mobile, SaaS, ERP/CRM and technology consulting. This is not a validated complete service catalog, and service prioritization needs business-owner review.

**Vision:** A local-first discovery-first intelligence workspace that improves the quality and reproducibility of business research, starting with website modernization and extensible to other approved VSPH services.

## 2. Goals and non-goals

Goals: reduce manual search and audit effort; prioritize relevant businesses; preserve evidence for every important claim; avoid duplicate work; provide trustworthy contact context; allow repeatable research under bounded resource/cost limits; operate without mandatory paid infrastructure.

Non-goals: automatic contacting, guaranteed purchasing intent, general-purpose autonomous computer access, a replacement CRM, intrusive security scanning, public SaaS deployment, private personal data collection or broad unsupported claims about prospects.

## 3. Users and jobs to be done

- Business development researcher: discover prospects for a specific sector/location/service; inspect reasons and decide where to spend outreach effort.
- Reviewer/manager: understand why a lead qualified, validate evidence, approve or reject results, export selected prospects.
- Local operator/developer: configure providers, sources, budget, jobs and backups; inspect trace events and errors; compare model/harness behavior.

Initial deployment is a single local operator instance even if the intended users include multiple business development staff. Shared access and role-based authorization are not V1 assumptions.

## 4. Round 01 — complete decision register

| Question | Baseline answer | Status |
| --- | --- | --- |
| Services | Web solutions/modernization first; custom software second; other services later | Website focus confirmed; detailed mapping proposed |
| Intended users | Business development team, initially single operator | Proposed |
| Geography | Configurable per campaign (India and international possible) | Proposed |
| Industries | Industry-agnostic configurable targeting, pilot limited to selected sectors | Proposed |
| Company size | Configurable; prioritize SMEs and small businesses | Small business emphasis confirmed; defaults proposed |
| Opportunity types | Explicit requests plus inferred evidence-backed needs | Proposed |
| Discovery strategy | Approved public open-web discovery, predefined sources, manual seeds | Proposed |
| Contacts | Maximize relevant public business/professional contacts, ranked by role relevance | Proposed |
| Evidence | Claim-linked sources and confirmed/probable/speculative/unknown distinctions | Proposed |
| Volume | User-configurable; 20 qualified opportunities initial pilot goal | Proposed, not SLA |
| Frequency | Manual, scheduled; continuous later | Proposed |
| Budget | Free by default, optional explicitly funded API usage | Proposed |
| Human involvement | Autonomous research/initial qualification, human review of final leads | Proposed |
| Success | Relevance and evidence accuracy first, then volume/cost/speed | Proposed |
| Extra | Website audits, traceability, exports, deduplication, durable progress | Proposed |

## 5. Targeting and opportunity policy

Candidate sectors (hypotheses, not established VSPH customers): manufacturing (catalogs), retail (digital presence/e-commerce), real estate (listings/enquiries), healthcare clinics (public appointment experience), education (admissions), professional services (enquiry conversion), hospitality (public booking UX), logistics (legacy public interfaces). Geography and size must be configurable. Do not assume sector membership implies need or budget.

Primary opportunities: outdated or poorly functioning websites, no discoverable official site, poor responsive experience, broken public navigation/catalogs, inadequate customer enquiry mechanisms, and explicit website-development requests. Secondary: e-commerce and custom software where evidence supports them. Future: CRM/ERP, mobile, SaaS and broader consulting.

Additional signals: funding, facility/market expansion, hiring, public digital transformation initiatives, technology tenders and procurement. Treat each as context or a hypothesis, not proof of intent. Hiring may indicate in-house preference. Copyright year, framework, WordPress use, visual style and site age alone are insufficient.

Missing site vs unavailable site: absence of search evidence is not proof that a business has no website. A timeout or blocked request is not proof that the website is broken. Identify alternative domains/aliases and state confidence.

## 6. Functional requirements

| ID | Requirement | Acceptance intent |
| --- | --- | --- |
| PR-01 | Campaign configuration | User can set industry, geography, size, service, source policies, lead target and budgets; preview before starting |
| PR-02 | Candidate discovery | Discover from approved public sources and manual seeds; preserve provenance and failed/partial searches |
| PR-03 | Entity resolution | Verify company identity and official domain, merge known aliases conservatively and keep ambiguous entities for review |
| PR-04 | Screening | Run low-cost checks before heavy audits; record why candidates advance, skip or fail |
| PR-05 | Website audit | Inspect public website availability, HTTPS, metadata, responsive layout, navigation, performance and accessibility as supported; capture evidence |
| PR-06 | Opportunity synthesis | Map observed issue to approved VSPH service, explain potential benefit and unknown purchase intent |
| PR-07 | Adaptive research | Investigate evidence gaps using permitted tools with explicit time/page/model budgets |
| PR-08 | Contact research | Collect relevant publicly listed professional roles, official channels and profile/source URLs; never fabricate contact details |
| PR-09 | Evidence verification | Every factual opportunity claim references captured evidence; conflicting or missing sources remain visible |
| PR-10 | Qualification | Separate website-health, commercial opportunity and confidence; deterministic gates prevent unsupported qualification |
| PR-11 | Deduplication/history | Reuse stable company identity, maintain separate dated audits/runs, avoid duplicate exports within selected scope |
| PR-12 | Review | Approve, reject, defer, annotate and re-evaluate; preserve human feedback and history |
| PR-13 | Results | Browse/filter/sort opportunities, inspect audit and contacts, export CSV/JSON with provenance |
| PR-14 | Execution control | Start, cancel and resume; live progress and explicit terminal reasons; browser close does not cancel |
| PR-15 | Provider configuration | Select GPT/OpenAI BYOK or local Ollama, discover models, validate capability and connection |
| PR-16 | Cost/resource controls | Preview limits; enforce request/page/time limits; no unapproved paid usage or provider fallback |
| PR-17 | Knowledge management | Version services, customer profiles, exclusions, signal rules and qualification rules |
| PR-18 | Source management | Configure permitted sources, credentials and rate policy; surface blocks and quotas |
| PR-19 | Scheduling | Manual in core MVP; scheduled local runs when worker reliability is verified; missed runs visible |
| PR-20 | Evaluation | Record reviewer feedback and compare deterministic/agent methods on stable fixtures |
| PR-21 | Data lifecycle | Export, back up and delete local data under a documented retention policy; no lead data in repository |
| PR-22 | Transparency | Expose model selection, evidence age, run history, audit coverage and unknowns |

## 7. Website audit and qualification

Audit categories: HTTP reachability and response status; HTTPS/TLS validity; page titles/descriptions/headings and crawlability; desktop/mobile rendering and overflow; broken sampled links; public enquiry functionality (observe only); lab performance via Lighthouse where feasible; automated accessibility issues (not full conformance); publicly detectable technology with confidence; optional visual assessment when model supports images. Record URL, timestamp, tool/version, viewport, raw metric and limitations. A lab score is not actual user experience. Do not infer exploitability from a technology fingerprint.

Proposed score formula (experimental): improvement need 30%, service fit 30%, commercial potential 20%, contact availability 10%, evidence quality 10%. Each factor 0–100; weighted score 0–100. Illustrative thresholds: 80+ high priority, 60–79 review, below 60 low priority. Unknown factors must not be silently treated as known; provisional policy must define how missing information affects score and qualification. Evidence confidence is separately shown; a high score never bypasses identity/evidence gates.

Separate:
- Website health: observed technical/UX condition, with coverage and measurement context.
- Opportunity: inferred suitability for VSPH and possible business benefit.
- Confidence: quality, freshness, independence and consistency of supporting evidence.
- Sales intent: explicit, inferred need, unknown or contradictory; never claim a confirmed buyer without evidence.
- Human disposition: pending, approved, rejected or deferred; not the same as machine qualification.

Lead gates: identity verified; at least one materially relevant supported issue or explicit request; mapped approved service; evidence accessible in artifact store; no exclusion/policy violation. Missing contact does not necessarily invalidate a sound opportunity. Research may end in inconclusive, rejected, qualified or error outcomes.

## 8. Required lead fields

Company ID/name; domain/site status; region and industry if established; source references; discovery and audit times; observed issues with severity/coverage; audit artifact references; service mapping; opportunity rationale and score components; confidence and uncertainty; contact role/name/public channel/source and verification state; review state/reasons; campaign/run/model/knowledge/rules versions; last researched timestamp. Unknown is a first-class value.

Contact priority depends on business context: owner/founder/managing director for SMEs; marketing, digital, operations or technology leads where relevant. Prefer public official business channels and professional information intended for business contact; no private addresses, guessed emails represented as verified, hidden profiles, purchased lists without approval, or unnecessary personal data.

## 9. Product experience

Discovery-first local browser workspace: Overview, Discover (search, skill launcher, ranked result cards, adaptive canvas and contextual company detail), Collections, Campaigns, Research Runs, Knowledge and Settings. Full-screen evidence views may supplement panels. Optional contextual chat is an alternate entry point, never a prerequisite. CLI remains valid. See [UX](06_design.md) and [workspace](16_DISCOVERY_WORKSPACE.md).

## 10. Success metrics and validation

| Metric | Definition |
| --- | --- |
| Qualified lead precision | Reviewer-confirmed relevant leads / reviewed research-qualified leads |
| Evidence accuracy | Audited claims supported by cited evidence / audited factual claims |
| Evidence coverage | Important claims with valid provenance / important claims |
| Duplicate rate | Unintended duplicate identities / discovered records |
| Opportunity yield | Research-qualified leads / unique candidates investigated |
| Contact coverage | Qualified businesses with at least one relevant public business channel / qualified businesses |
| Cost | Actual provider usage and estimated cost per qualified lead; local resources reported separately |
| Throughput | Candidates audited and qualified leads per elapsed run |
| Recovery | Successfully resumed interrupted jobs without lost/duplicate durable results |
| Review usability | Time to verify a lead, reviewer reasons and false-positive patterns |

Do not conflate user approval with eventual sales conversion. Evaluate against a deterministic baseline with the same candidate inputs, sources and constraints where possible; include unsuccessful runs and missing-data cases. Numeric release thresholds require pilot evidence and business approval.

## 11. Risks, assumptions and open product decisions

No complete internal service catalog or approved customer profiles yet. Search access may be limited or paid; local models may not be capable enough; website observations may be transient; low website health may correlate poorly with commercial intent. Public site content may be misleading or malicious. Contact collection needs source-specific and jurisdictional privacy review. Schedule requires host uptime. Do not assume every region has equivalent source access.

Open: first pilot industries/geography, service catalog/price bands, exact exclusion rules, accepted evidence freshness, score calibration, review workflow/feedback ownership, contact and artifact retention, authorized data sources, pilot success thresholds. The owner should approve changes that affect business policy.


## 12. Expanded product contract (v0.2)

See [Discovery](07_DISCOVERY.md) for source and contact scope, [Website Audit](08_WEBSITE_AUDIT.md) for observation requirements, [Data](10_DATA.md) for evidence semantics and proposed unknown-factor score intervals, [Design](06_design.md) for interaction contracts and [Evaluation](11_EVALUATION.md) for review metrics. Research-qualified and human-approved remain distinct. Numeric thresholds in these documents are proposed, not business-approved. [Decision register](14_DECISIONS.md) records outstanding owner approvals.

## v0.3 product requirements

Coordinator direction: dashboard and Google Maps-inspired skill/search/results/detail interaction, optional chat. A geographical map is not required; detailed navigation and A2UI remain proposed.

| ID | Requirement |
| --- | --- |
| UX-01 | Find stored intelligence using text and facets without model calls; distinguish stored lookup from new research. |
| UX-02 | Select skill, supply inputs, preview source/model/limits and explicitly start. |
| UX-03 | Browse partial/final ranked results, select lead and inspect evidence without losing query. |
| UX-04 | Contextual intelligence canvas shows relevant summary, progress, detail or comparison, not decorative metrics. |
| UX-05 | Save/compare/review independently of qualification; export scoped sourced records. |
| UX-06 | Optional assistant explains scoped evidence and drafts validated research plans. |
| UX-07 | Subject to feasibility, optional A2UI forms/comparisons with conventional fallback. |
| UX-08 | Actual source/provider status, usage, recovery and limitations; no invented progress. |

Measure successful task completion, time to evidence-backed review, result quality and error recovery against deterministic workflow. Exact MVP optional features, skill taxonomy, persistence, map support and thresholds await review.
