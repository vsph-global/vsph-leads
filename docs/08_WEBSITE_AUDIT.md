# Website Intelligence and Opportunity Audit Specification

**Version:** 0.3 | **Status:** Proposed check catalog | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [Discovery](07_DISCOVERY.md) · [Data](10_DATA.md) · [Evaluation](11_EVALUATION.md)

## 1. Purpose

Convert the business hypothesis "this website may need improvement" into reproducible observations. An audit is an external, non-invasive snapshot of public pages; not a penetration test, compliance certification, redesign estimate or determination that a company will buy services. An apparent old design, framework or copyright date is not a failure by itself.

## 2. Audit stages

1. Resolve official website; if identity uncertain, collect evidence before attaching findings to a company.
2. Cheap screen: DNS/HTTP reachability where permitted, HTTPS availability, status/redirect, HTML size/type, titles, description, headings, viewport metadata, public navigation and contact hints.
3. Select representative pages: homepage, service/product, public contact and bounded critical links. Record why each page was selected.
4. Deep audit: clean browser context, desktop/mobile rendering, layout measurements, sampled navigation, optional performance/accessibility tooling. Avoid form submission and interaction with account/payment flows.
5. Normalize findings, record coverage and missing-data reasons. Store selected artifacts, not unrestricted site mirrors.
6. Researcher maps supported findings to approved VSPH services and assesses potential business implications, with uncertainty. Qualification uses deterministic gates.

## 3. Initial check catalog

| ID | Observation | Evidence and interpretation |
| --- | --- | --- |
| A-01 | HTTP status / reachability | URL, timestamp, final status and error; 403/429 is blocked/rate-limited, not broken site |
| A-02 | HTTPS and certificate validity | Standard connection/validation result; no intrusive security probing |
| A-03 | Redirect behavior | Redirect chain, canonical target, cap; cross-domain identity requires review |
| A-04 | Title/description/headings | Missing or duplicated on sampled pages; not proof of search ranking |
| A-05 | Indexability hints | robots meta/header and policy where permitted; not proof of actual index coverage |
| A-06 | Mobile viewport/overflow | viewport size, document scroll width and screenshot; account for intentionally scrollable elements |
| A-07 | Public navigation | Sampled relevant links, target and status; distinguish external access errors |
| A-08 | Resource/performance observations | Lab conditions, loading metrics, asset size; repeated runs where feasible |
| A-09 | Automated accessibility | Tool rule ID, element excerpt and severity; not a WCAG compliance certification |
| A-10 | Public enquiry path | Visible link, form or contact channel; presence/absence only, no submission |
| A-11 | Public business information | Observable service/catalog/contact completeness; missing content may be intentional |
| A-12 | Technology hints | Observable headers/markup and detector confidence; do not infer vulnerability or age solely from stack |
| A-13 | Visual modernization | Optional model or human assessment with screenshot and stated rationale; subjective, not sole qualification evidence |
| A-14 | Missing website | Evidence from discovery and official source where available; use not_discovered unless confirmed |

Check statuses: pass, finding, unknown, blocked, error, not_applicable, not_run. Severity describes observed impact: critical usability blocker, major friction, minor improvement, informational; exact severity rubric is draft and must be calibrated. Never equate missing measurement with failure or success.

## 4. Measurement protocol

Proposed desktop 1366x768 and mobile 390x844 viewport profiles, fresh isolated context, no logged-in state, documented browser version, locale, network/throttling policy and timestamp. Capture bounded screenshots and relevant DOM evidence. Record device emulation vs physical device. Do not ignore browser certificate errors to force a pass. Limit navigation duration, subrequests, bytes, artifact size and heavy tasks; close context even on cancellation. Disable unneeded capabilities and isolate active untrusted content as specified in security.

Lighthouse optional for deep lab audits; performance varies with host and network. Record version, run conditions, metrics and median of repeated measurements where feasible. On a low-resource machine, run only one heavy task and label unreliable or unavailable lab measurements. No use of hosted audit services unless separately authorized. Reference: [Lighthouse variability](https://github.com/GoogleChrome/lighthouse/blob/main/docs/variability.md). Automated accessibility findings are limited to tests actually run; manual review may be required.

## 5. Audit record and confidence

Audit: audit_id, company/site ID, run ID, check catalog version, tool versions, page plan, started/completed, viewport, environment, coverage, artifact refs. Finding: check ID, status, metric/unit, threshold/rule version, severity, URL, selector or excerpt, evidence IDs, captured_at, limitation. Each check must have a deterministic or human-readable interpretation. Audit freshness is separate from company identity freshness.

Website health index (optional experimental display): define an applicable-check weight rubric per version; calculate only measured checks, display coverage (measured applicable weight / intended applicable weight), suppress numeric index when coverage is insufficient. Do not compare scores across rubric versions without context. Lighthouse category scores remain original tool metrics, not overall health.

## 6. Commercial mapping

| Observed issue | Potential service | Limitation |
| --- | --- | --- |
| Reproducible mobile overflow and inaccessible navigation | Responsive modernization | No proof of lost sales |
| Broken product/service links | Catalog or content redevelopment | Temporary issue possible |
| Slow lab loading, heavy resources | Performance optimization | Lab result does not establish real-user metrics |
| Missing visible enquiry channel on sampled pages | Enquiry UX improvement | Business may intentionally use offline channels |
| No discoverable official site | Website creation opportunity for review | Site may exist but not be indexed |
| Public request for developer | Web development | Verify date, scope, eligibility and status |

Record observation, inference and recommendation separately. Commercial budget, authority, timing, willingness and current vendor relationships remain unknown unless supported. Findings must reference evidence; the model cannot invent metrics or assert a guaranteed business benefit.

## 7. Acceptance scenarios

Synthetic sites: responsive healthy site, mobile overflow, broken internal links, redirect, intentional horizontal carousel, rate-limited response, unavailable DNS, certificate failure, dynamic rendering, no contact path, accessible sample and clear automated accessibility issue. Include a malicious page as a negative fixture. Tests must distinguish blocked/error/unknown from verified issue, check bounded navigation, verify artifact references and replay measurements under a pinned environment. Measure false positive/negative rates per check on reviewed samples.

## v0.3 contextual audit presentation

Company detail displays page URL, check status, environment/viewport, timestamp, measurement, coverage, limitations and safe evidence refs. Desktop/mobile screenshots are optional managed artifacts where authorized; no visual claims from static HTML. Opening detail reads stored data. Refresh/deep research requires bounded run draft and retains history. Blocked, missing and not-run are not failed checks. See [workspace](16_DISCOVERY_WORKSPACE.md).
