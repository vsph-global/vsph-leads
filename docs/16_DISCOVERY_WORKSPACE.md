# Discovery Workspace — v0.3

**Status:** Proposed interaction specification; not implemented. [Product UX](06_design.md) · [Skills](15_SKILLS.md) · [Data](10_DATA.md)

## 1. Desktop wireframe (fictional labels)

```text
+--------------------------------------------------------------------------+
| VSPH Intelligence        Search stored intelligence...   [Search] [Ask] |
|                           Mode: Stored results / New research            |
|                           [Discover] [Audit] [Opportunity] [Contacts]    |
+-----------+----------------------------+---------------------------------+
| Overview  | Filters / sort / scope     | Intelligence canvas             |
| Discover  | Results (actual count)     | Selected business / close       |
| Saved     | [ ] Example business A    | Overview Audit Evidence Contacts|
| Campaigns |     sector / region        | Website health / fit / coverage |
| Runs      |     observed issue         | Observation -> evidence -> fit |
| Knowledge | [ ] Example business B    | Purchase intent: unknown        |
| Settings  |     evidence / review      | Save / Review / Investigate     |
|           | Card / table view          | Optional assistant drawer       |
+-----------+----------------------------+---------------------------------+
```

Compact nav and search/skill bar remain while result/detail panels change. Resizable panels optional; preserve minimum readable widths. Narrow viewport stacks result and detail with back restoring query/selection/scroll. Optional assistant drawer does not obscure required confirmations.

## 2. State transitions

| State | Visible content / action |
| --- | --- |
| No results yet | Recent stored queries/campaigns, seed import, skill suggestions; no invented stats |
| Stored search | Query/facets/sort, stable paginated results, actual counts and as-of scope; no inference/new discovery |
| Skill selected | Typed draft and preflight; cancel retains prior results |
| Queued/running | Actual stage counts, elapsed/status, partial results, cancellation; replay after SSE reconnect |
| Results available | Rank by approved rubric, filter/inspect; score intervals and source gaps visible |
| Selected lead | Adjacent tabbed profile/evidence/review; read stored data only |
| Multi-selection | Comparison under common rubric/time context; missing evidence not zero |
| Failed/partial/cancelled | Retain last valid results, stop reason, recovery action; no invented completion |
| Stale | Timestamp, refresh draft, historical evidence preserved |

## 3. Result and detail

Card: identity, industry/region when known, website status, supported issue/service fit, score/interval where available, confidence/coverage, review/contact status, saved membership. Scores are priority estimates, not purchase probabilities. Details: Overview (identity, fit, caveats), Audit (checks, coverage, viewport, artifacts), Evidence (source, timestamp, excerpt, limitations), Contacts (public business channel/role, provenance, unknown), History (runs, audits, reviews). Deep link by stable ID and scope, never transient index.

Canvas before selection: relevant summary of current result set or active progress. After selection: detail. Multi-select: comparison. No data: next actions rather than decorative charts. Aggregates count actual distinct scoped records and disclose denominator/unknown. Geographic view only if separately justified with permitted coordinates, source/provider/licensing; not a requirement.

## 4. Interactions and persistence

Stored lookup/new research visibly distinct. Skill click drafts; start explicitly confirms effective source/model/budget. Existing result filters are read-only; changed run config starts a new run. Save membership idempotent; human approve/reject/defer independent of saved status. Export preview includes scope/provenance, no model call. Preserve query/facets/sort/scroll/selected IDs/panel in session; durable preferences and collections subject to approved schema. No live action on hover or map movement.

## 5. Verification

Synthetic fixtures; test keyboard/focus restoration, narrow layout, detail/back context, filters/pagination/sort, empty/loading/partial/error/stale/blocked, collection independence, score/unknown semantics, reconnect and explicit confirmation. Core flows without assistant/A2UI. Pixel-level design, usability approval and exact route boundaries pending.
