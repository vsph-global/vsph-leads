# Ownership and parallel execution

A = designated coordinator @ThunderKhan; B = colleague (login/access not supplied). Assignments and path boundaries are agreed by the coordinator. One active implementation ticket per person; no shared writable branches. Use the [single-PR workflow](README.md#single-pr-workflow) for starts, review and closure. No pre-merged claim is needed.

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

All four experiments are independent and may use their own dependency manifests and test environments inside their reserved directories. No root manifests, shared Python package, production database, root CI or generated files are required. Each developer may write only their own spike directory and their own ticket unless explicitly authorized for a shared change.

The common interchange is UTF-8 JSON, using synthetic inputs only. For the 006 integration, 033 provides a fixture document containing schema_version = 1, candidate_id, website_url (synthetic fixture URL), observations (each with evidence_id, check_id, status, source_url, captured_at UTC, excerpt or measured value, and limitations). Status uses the audit specification; stable evidence IDs are unique within the fixture. No source found, blocked, error and unknown are not treated as verified issues. A's mock tool accepts this fixture shape and emits a structured assessment referencing candidate_id and evidence_ids, with unknowns and stop_reason. Each producer publishes its own fixture examples, run instructions, tests and limitations; no cross-directory writes or imports during independent experiments. 032 produces candidate hints with schema_version = 1 and candidates containing candidate_id, name, website_url (nullable), source_url, observed_at UTC, attribution, and explicit result status. 034 produces schema_version = 1, candidate_id, contacts containing public business channel or role, source_url, captured_at UTC, excerpt, relevance_reason and limitations; no contact is represented by an explicit unknown status. Each uses self-contained synthetic inputs. 006 alone reconciles synthetic candidate IDs and adapts fixtures; no changes to 004's existing audit input contract. 006 owns the joining adapter and verifies matching candidate/evidence references, not a second audit or runtime implementation.

006 also records the jointly reviewed versioned source-adapter input/output and error contract (query, candidate records, provenance, quota/blocked/unknown outcome), chosen dependency constraints and fixture examples before 007/008 can be claimed in parallel. 007 implements the shared interface; 008 tests its isolated adapter against that agreed contract and conforms to the integrated version before 010. If contract or dependency requirements are not settled, serialize 007 before 008 rather than independently inventing a second interface.

## Production ownership

007 establishes extension points, typed contracts, API fixtures, dependency manifests and feature registration. 008 may begin with local fixtures in parallel only using the agreed 006 contract; shared manifest changes remain serialized. B asks A to land dependency additions and shared contracts first; never modifies common lockfiles, migrations, route/client registration or A modules concurrently. A consumes B interfaces, never rewrites B-owned engines while B is active. Any exception needs explicitly serialized path handoff. These are proposed boundaries, not existing code; confirm exact paths against the other active branch before claim. Pause incompatible changes; path isolation does not guarantee semantic compatibility.

M0: 004, 032 and 033 are integrated; the coordinator reassigned 033 and 034 to A on 2026-12-07. 034 is the current A assignment; verify current Git before starting. 006 waits for the four probes' integration and actual acceptance evidence. After M0 go/no-go: 007 / 008. Later possible pairs (only when dependency evidence exists): 009 / 011; 012 / 013; 015 / 013; 017 / 016; 018 / 021; 020 / 019; 022 / 023; 026 / 025; 028 / 024 or 027; 030 / 029. Rebalance by actual workload.

Before work, check assignments, known active branches/open PRs and exact write paths; publish the branch/draft of the same implementation PR or notify the team to prevent overlap. Keep shared docs, manifests and other owners' code read-only unless explicitly assigned. Record any coordinator-approved successor assignment in the current PR if useful; do not require it. Merge accepted scoped changes only, recheck compatibility, sync again. No separate claim/closure PR, automatic merging or force push.