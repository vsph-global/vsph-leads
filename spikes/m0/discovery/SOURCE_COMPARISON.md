# Source comparison — discovery feasibility (LEADS-032)

**Status:** Documentation review for owner decision, 2026-12-04. **No live API
calls were made and no source is approved.** Terms, quotas and prices change;
re-verify every link before enabling a source. This is not legal advice.

The product spec requires an approved source register with permission/license,
review date, allowed fields, rate/quota limits, attribution and region coverage
(`docs/07_DISCOVERY.md` §2). The candidate discovery and identity steps remain
separate: a result row is a **hint**, not a verified business identity.

## Comparison

| Source | Permission / license | Coverage | Quota / cost | Fields | Main gaps |
| --- | --- | --- | --- | --- | --- |
| Operator CSV/URL seeds | Operator-supplied; operator confirms rights and lawful basis | Known businesses only | No API quota; no direct cost | Whatever the operator supplies (name, website, city, source URL) | No discovery of unknown businesses; stale or incomplete; duplicate handling is local only |
| OpenStreetMap via Overpass API or licensed extract | ODbL 1.0: attribution to OpenStreetMap contributors and share-alike for derived databases ([copyright](https://www.openstreetmap.org/copyright)) | Varies by region; POI/company tagging is uneven | Public Overpass instances are fair-use/rate-limited and not sized for bulk extraction; self-hosting or an extract avoids that | Name, address, website/contact tags where mapped | `website` tags are often missing (missing ≠ no website); attribution/share-alike obligations; instance policy must be reviewed |
| Public Nominatim (OSM) | ODbL; usage policy | Geocoding, not business discovery | Hard limits: max 1 request/s, no systematic queries or bulk POI extraction; bulk tasks restricted ([policy](https://operations.osmfoundation.org/policies/nominatim/)) | Address/place results | **Unacceptable for bulk business discovery**; use an OSM extract or self-hosted instance instead |
| Public search APIs (e.g. Brave Search API, Google Places API, SerpAPI) | Vendor terms; redistribution and caching restrictions vary | Broad web/place coverage | Paid tiers and quotas; exact pricing must be quoted at onboarding; no default paid vendor | Name, URL, snippet/place fields | Cost and license limits; snippets are discovery hints; paid use needs explicit owner opt-in and a budget |
| Public directories and trade associations | Per-directory terms; automated collection often restricted | Sector/region specific | Usually free to browse; no collection quota granted | Varies by directory | Reuse/licensing is unclear; do not scrape without written permission; manual lookup only |
| Licensed business datasets | Commercial license | Vendor-dependent, often strong | Paid; procurement and contract review | Vendor schema, often firmographic | Cost and contract lead time; coverage and permitted fields need vendor review |

## Recommendation for owner approval

1. **Baseline now — operator CSV/URL seeds.** Deterministic, zero cost, explicit
   provenance, and already implemented in this spike. Suitable for a controlled
   pilot and as the reproducibility baseline for LEADS-006.
2. **First automated candidate — OpenStreetMap through a reviewed Overpass
   instance or a licensed extract.** It has an explicit open license, a real
   geographic query surface and no mandatory per-call fee. Approval must include
   attribution display, share-alike review, instance selection, rate limits and
   a coverage check for the pilot region. Do not use the public Nominatim
   service for systematic POI discovery.
3. **Paid search API — opt-in only after a budget decision.** It likely gives the
   best coverage, but introduces per-call cost, caching/redistribution limits and
   a vendor dependency. It should not be the default or a silent fallback.
4. **Directories and licensed datasets — case-by-case.** Use manual lookup or a
   written agreement; no scraping and no assumption that public visibility
   grants reuse.

No single source should be treated as complete. Keep "no website found" as
`not_discovered`, not as proof that a business has no website.

## Conditions before any live source is enabled

- Owner-approved source register entry: policy/license URL, review date,
  allowed fields, attribution requirement, quota/rate settings and region.
- Written rate limits and stop-on-denial behavior; no CAPTCHA, login or
  anti-bot bypass.
- Attribution rendering and, for ODbL-derived data, a share-alike assessment.
- Synthetic replay tests first; then a small controlled sample with recorded
  cost/quota observations.
- Retention/privacy review for any business contact fields (O-07) and a budget
  decision for any paid access (O-11).

## Open decisions touched

- **O-02** initial pilot geography and sectors — needed to judge coverage.
- **O-03** authorized discovery providers and data licenses — this document is
  input, not the decision.
- **O-11** paid run budget and provider pricing — required before any paid API.

## Current verification status

- Source comparison: documentation review completed 2026-12-04 (links above).
- Live quota/coverage tests: **NOT RUN** — no requests made, no credentials or
  approvals used.
- Synthetic contract tests: **PASS** — `python -m pytest spikes/m0/discovery/tests -q` (20 passed).
