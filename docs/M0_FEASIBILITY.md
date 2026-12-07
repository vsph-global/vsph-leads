# M0 — Feasibility evidence and fixture interchange

**Status:** Existing synthetic probes; integration and go/no-go pending. Technical reference, not a ticket or assignment.

| Probe | Source and reproduction | Historical record |
| --- | --- | --- |
| Bounded model/tool runtime | [runtime](../spikes/m0/runtime/README.md) | [004](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-004-bounded-research-spike.md) |
| Business discovery | [discovery](../spikes/m0/discovery/README.md) | [032](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-032-business-discovery-probe.md) |
| Website audit | [website](../spikes/m0/website/README.md) | [033](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-033-website-audit-probe.md) |
| Contact research | [contacts](../spikes/m0/contacts/README.md) | [034](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-034-contact-research-probe.md) |

See [historical tracker](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/README.md) for actual recorded test/review evidence and exact-revision acceptance exceptions for 004/033; do not generalize those exceptions. The 032 review discrepancy and 034 corrective verification/acceptance remain unresolved in the pre-reset record. This revision claims no new test or review.

## Fixture-only interchange v1

Preserved from [historical ownership](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/OWNERSHIP.md); numbers refer to former records only.

The common interchange is UTF-8 JSON, using synthetic inputs only. For the future integration, the website probe (historical 033) provides a fixture document containing schema_version = 1, candidate_id, website_url (synthetic fixture URL), observations (each with evidence_id, check_id, status, source_url, captured_at UTC, excerpt or measured value, and limitations). Status uses the audit specification; stable evidence IDs are unique within the fixture. No source found, blocked, error and unknown are not treated as verified issues. A's mock tool accepts this fixture shape and emits a structured assessment referencing candidate_id and evidence_ids, with unknowns and stop_reason. Each producer publishes its own fixture examples, run instructions, tests and limitations; no cross-directory writes or imports during independent experiments. The discovery probe (historical 032) produces candidate hints with schema_version = 1 and candidates containing candidate_id, name, website_url (nullable), source_url, observed_at UTC, attribution, and explicit result status. The contact probe (historical 034) produces schema_version = 1, candidate_id, contacts containing public business channel or role, source_url, captured_at UTC, excerpt, relevance_reason and limitations; no contact is represented by an explicit unknown status. Each uses self-contained synthetic inputs. The integration adapter alone reconciles synthetic candidate IDs and adapts fixtures; no changes to 004's existing audit input contract. The integration adapter owns the joining adapter and verifies matching candidate/evidence references, not a second audit or runtime implementation.

## Outstanding feasibility gates

- Verify four probes against actual acceptance evidence; preserve review limitations and assess risk.
- Join controlled fixtures with explicit identity mapping; reject cross-company/evidence mismatches and preserve unknown/blocked semantics. Do not modify producer contracts just to pass.
- Produce reproducible report, stop reason, interruption/recovery, deterministic comparison, actual or NOT RUN measurements for model/source access, cost, latency and RAM.
- Review source-adapter contract (query, candidates, attribution, errors/quota/blocked/unknown), dependencies and fixtures before shared contract/adapter implementation in parallel.
- Obtain human go/no-go with scope and risks. Synthetic tests alone establish neither permitted live coverage nor provider suitability; live tests require explicit authorization.

See [historical integration proposal](https://github.com/vsph-global/vsph-leads/blob/a1df24f23131595b8b5ea3f0467404991356cab2/docs/tickets/LEADS-006-feasibility-gate.md). The new backlog places this outcome in [TCT-001](tickets/TCT-001-m0-integration.md); no owner or new acceptance asserted here.
