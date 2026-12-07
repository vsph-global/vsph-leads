# Ownership and parallel execution

A = designated coordinator @ThunderKhan; B = colleague (login/access not supplied). Swap only by coordinated claim. One active implementation ticket per person; the other developer reviews. If the team expands, record one named owner and independent reviewer (or pending reviewer nomination until review) for each distinct reservation; no shared writable branches.

| Writable area | Single writer |
| --- | --- |
| spikes/m0/runtime/ | A / LEADS-004 |
| spikes/m0/discovery/ | B / LEADS-032 |
| spikes/m0/website/ | A (@ThunderKhan) / LEADS-033 — coordinator reassignment 2026-12-07 |
| spikes/m0/contacts/ | A (@ThunderKhan) / LEADS-034 — coordinator reassignment 2026-12-07 |
| spikes/m0/integration/ and docs/tickets/results/ | A / LEADS-006 after all four probes |
| Python shared contracts, storage/migrations, API, CLI, workflow integration, harness/providers, knowledge/qualification | A |
| Discovery adapters, audit/network/browser engines, contact research and corresponding isolated tests | B |
| Frontend root, route/client contracts, manifests/lockfiles, CI and shared config | A |
| Frontend feature folders and their own tests | B |
| STATE, tracker, root docs and integration tests | A/integrator |

## M0 shared handoff (fixture-only contract v1)

All four experiments are independent and may use their own dependency manifests and test environments inside their reserved directories. No root manifests, shared Python package, production database, root CI or generated files are required. Each developer may write only their own spike directory and their own ticket; coordinator alone updates shared records.

The common interchange is UTF-8 JSON, using synthetic inputs only. For the 006 integration, 033 provides a fixture document containing schema_version = 1, candidate_id, website_url (synthetic fixture URL), observations (each with evidence_id, check_id, status, source_url, captured_at UTC, excerpt or measured value, and limitations). Status uses the audit specification; stable evidence IDs are unique within the fixture. No source found, blocked, error and unknown are not treated as verified issues. A's mock tool accepts this fixture shape and emits a structured assessment referencing candidate_id and evidence_ids, with unknowns and stop_reason. Each producer publishes its own fixture examples, run instructions, tests and limitations; no cross-directory writes or imports during independent experiments. 032 produces candidate hints with schema_version = 1 and candidates containing candidate_id, name, website_url (nullable), source_url, observed_at UTC, attribution, and explicit result status. 034 produces schema_version = 1, candidate_id, contacts containing public business channel or role, source_url, captured_at UTC, excerpt, relevance_reason and limitations; no contact is represented by an explicit unknown status. Each uses self-contained synthetic inputs. 006 alone reconciles synthetic candidate IDs and adapts fixtures; no changes to 004's existing audit input contract. 006 owns the joining adapter and verifies matching candidate/evidence references, not a second audit or runtime implementation.

006 also records the jointly reviewed versioned source-adapter input/output and error contract (query, candidate records, provenance, quota/blocked/unknown outcome), chosen dependency constraints and fixture examples before 007/008 can be claimed in parallel. 007 implements the shared interface; 008 tests its isolated adapter against that agreed contract and conforms to the integrated version before 010. If contract or dependency requirements are not settled, serialize 007 before 008 rather than independently inventing a second interface.

## Production ownership

007 establishes extension points, typed contracts, API fixtures, dependency manifests and feature registration. 008 may begin with local fixtures in parallel only using the agreed 006 contract; shared manifest changes remain serialized. B asks A to land dependency additions and shared contracts first; never modifies common lockfiles, migrations, route/client registration or A modules concurrently. A consumes B interfaces, never rewrites B-owned engines while B is active. Any exception needs explicitly serialized path handoff. These are proposed boundaries, not existing code; confirm exact paths against the other active branch before claim. Pause incompatible changes; path isolation does not guarantee semantic compatibility.

Initial independent frontier: 004, 032, 033, 034. 004, 032 and 033 are integrated; the coordinator reassigned 033 and 034 to A on 2026-12-07. 033's active reservation is released on closure; 034's reservation becomes effective with this metadata integration. Named claims remain ticket-specific. If different named people are assigned, all four may proceed concurrently; each uses a distinct branch and writable subtree. Shared docs and manifests remain read-only during implementation except the author's own ticket. Merge each independently only after path/diff checks and its standalone tests; 006 waits for all four. After M0 go/no-go: 007 / 008. Later possible pairs (only when dependency evidence exists): 009 / 011; 012 / 013; 015 / 013; 017 / 016; 018 / 021; 020 / 019; 022 / 023; 026 / 025; 028 / 024 or 027; 030 / 029. Work eligible frontier, not rigid calendar phases. A workload may be heavier; rebalance after M0.

All developers sync from canonical upstream, use [coordinator-authorized claims](README.md#coordinator-authorized-claims), reserve exact paths and contract version in the effective shared record, use separate branches, review each other's changes. A named coordinator instruction can initiate one combined metadata-only approval/claim; it never grants a competing reservation or an implementation merge. A/integrator alone reconciles tracker and STATE; author updates own ticket. Merge only reviewed exact revision, rerun cross-feature checks, sync again. No force push, automatic merging, unapproved live calls or implementation solely because a draft exists.
