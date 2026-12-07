# Discovery and Source Intelligence Specification

**Version:** 0.3 | **Status:** Draft for review, not an approved source policy | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [PRD](03_PRD.md) · [Audit](08_WEBSITE_AUDIT.md) · [Security](12_SECURITY.md)

## 1. Problem and strategy

A search engine result is not a lead. The system must discover real operating businesses, resolve their digital presence and determine whether public evidence justifies investigation. An LLM is not a source of truth or a substitute for access to search data. Separate candidate discovery, identity resolution, website screening and opportunity research. The initial focus is website development/modernization for small businesses, not indiscriminate collection of every domain.

Discovery should support three modes: approved source queries, explicitly configured open-web search adapters and operator-provided seeds. Seeds work without a search subscription; automated coverage requires at least one independently viable source.

## 2. Source categories and onboarding

| Source category | Use | Restrictions / limitations |
| --- | --- | --- |
| Operator CSV/URL seeds | Known businesses, controlled pilot, reproducible baseline | Validate and deduplicate; operator confirms authorization |
| Official company websites | Identity, services, public contacts, audit | Respect policies, rate limits and robots; domain may be stale |
| Public directories and trade associations | Sector/location discovery | Review directory terms and reuse licenses individually |
| Licensed geographic/business datasets | Local business candidates | Coverage and attribution; missing website field is not proof of absence |
| Public search API | Find official domains, discover candidates and investigate gaps | Quotas, pricing, licensing and terms; no default paid vendor |
| Official procurement and public announcements | Explicit requests and business signals | Verify freshness, scope and eligibility |
| Public professional pages | Role relevance and public professional contact channels | No login automation, private profile scraping or bypass |

Potential geographic data sources include licensed OpenStreetMap extracts or an approved Overpass instance. Public Nominatim is not a bulk business-directory discovery endpoint; do not use it for systematic POI extraction. Before enabling any OSM-derived source, review data attribution, license obligations, instance policy and geographic coverage. References: [OSM license](https://www.openstreetmap.org/copyright), [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/). No source is automatically approved by being public or free.

Search vendors, self-hosted metasearch and commercial directory APIs are candidates, not selected dependencies. Self-hosting a metasearch UI does not create unlimited lawful upstream search access. Avoid direct automated scraping of search engines or mapping products where their terms disallow it. No proxy rotation or CAPTCHA bypass. No paid provider without operator opt-in.

Source registry fields: source_id, display_name, adapter_type, permitted use, policy/license URL, review date, allowed data fields, rate/quota settings, auth reference, pricing version if relevant, attribution requirement, health status, enablement and region coverage. Disable unreviewed sources by default. Policy review is manual; a model cannot grant permissions.

## 3. Candidate acquisition

Campaign constraints: geographic region, industry, size preference, VSPH service focus, explicit/inferred demand, source allowlist, candidate/lead targets, exclusion policy and freshness. Deterministic query templates form the baseline (e.g. industry + city + business directory). Agent may propose additional queries using public context within campaign scope; validate length and content, deduplicate normalized queries and avoid confidential VSPH information.

Each search request is normalized to query, source, filters, cursor, maximum results and budget. Each result preserves source record ID, URL, name/snippet, observed time and attribution. Treat snippets as discovery hints, not confirmed facts. Support pagination and stop at source or campaign limit. Maintain search history so repeated campaigns do not start from zero.

Manual import schema: business_name, website_url, industry, city, region, country, source_url (all except at least one usable identity hint optional); report invalid rows separately. CSV should not execute formulas. No model required for import.

## 4. Identity resolution

Normalize host casing, IDNA, scheme, default ports, fragments and recognized tracking parameters; preserve meaningful paths and query parameters. Prefer a canonical official domain verified against name, location, official business references and site content. Registrable domain is a hint, not a universal primary key: shared platforms, franchises and multiple business units may share domains. Keep candidate and company identifiers separate until resolution.

Resolution states: verified, probable, ambiguous, unresolved, rejected. Website states: official_found, candidate_unverified, not_discovered, temporarily_unreachable, blocked, not_tested. An explicit official statement that no website exists can support a separate claim. Repeated absence is insufficient for certainty.

Rules: exact stable external IDs or corroborated aliases may be merged; similar names require additional evidence; conflicting address/domain information triggers review. Preserve merge lineage and discovery observations rather than silently discarding records. Reopening an existing company for a fresh audit is not a duplicate lead; avoid repeated export of the same opportunity unless requested.

## 5. Crawl and research contract

HTTP-first, same-domain public page retrieval where appropriate, browser fallback only when allowed. Prefer homepage, public services/product, contact/about and a bounded sample of representative links. Do not follow an unlimited link graph, downloads, logout/cart/checkout URLs or form actions. No personal session/cookies. Search/fetch/audit tools return typed observations and evidence IDs.

Crawl policy: robots/site-specific permissions, descriptive user agent where appropriate, per-origin throttling, capped response/body/decompressed size, timeout, redirect checks, MIME allowlist, safe public network egress. Revalidate all redirects and browser subresource requests. Retry transient failures only within budget; honor Retry-After and stop when explicitly denied. Missing robots policy is not affirmative authorization to violate terms.

Proposed conservative pilot defaults (not guaranteed feasible): 100 candidates per run, 20 qualified target, 20 page fetches per candidate including retries, at most one browser audit at a time, one request per origin in flight, minimum 2 s between requests to an origin unless stricter policy, 30 s request deadline, 5 redirects, 2 transient retries, 2 MiB decoded HTML limit. Global budget can be lower; stricter source policy always wins. Browser subrequests count against separate bounded request/byte limits. Actual defaults require benchmarking.

## 6. Candidate routing and contact research

Screen candidates before costly work. Explicitly out-of-scope, verified duplicate without new evidence, unsupported region or policy denial can be skipped with reason. An unavailable site can be a research signal, but not proof of poor quality. Do not disqualify missing websites solely because browser audit is impossible.

For promising candidates, investigate public contact/about pages, official business profiles and relevant roles. Rank by role/service relevance, evidence quality and freshness; avoid maximizing raw contact counts at the expense of relevance. Distinguish official business channel, public professional contact, unverified claim and unavailable. Do not infer mailbox formats or claim deliverability from syntax. No test emails, submissions, login access or collection of unrelated personal details.

## 7. Source quality and coverage evaluation

Track queries, unique results, duplicates, identity resolution rate, website resolution rate, source contribution, rejection reasons, timeouts, quota/cost and lead yield. Benchmark representative region/sector coverage against manually reviewed seed sets. Report missing source coverage and biased geographic representation. A source that produces many names but few verifiable businesses is not necessarily useful.

Acceptance: import repeatable; approved adapters return provenance; policy denial stops access; duplicate seeds converge safely; ambiguous identity stays unresolved; unavailable site is not fabricated; source pagination and quota termination are visible; unapproved paid requests never occur. The final search provider and licensed datasets are still open decisions.

## v0.3 search entry points

Distinguish stored intelligence lookup (no source or inference call) from candidate discovery (new bounded run). Search facets may include industry, geography, site/identity status, fit, confidence, freshness and review; unknown is explicit. Refinement over stored results is read-only; expanding source scope, refreshing stale evidence or invoking another skill requires draft/preflight/explicit start. Buttons and chat share adapters and identity/deduplication. Google Maps is a UX reference, not an authorized data source. See [skills](15_SKILLS.md) and [workspace](16_DISCOVERY_WORKSPACE.md).
