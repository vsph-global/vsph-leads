# LEADS-033 — Independent website audit feasibility

- Milestone: M0
- Status: IN_REVIEW (standalone implementation and Linux fixture verification recorded; Windows verification, distinct human review and upstream integration pending)
- Lane: A — reassigned from proposed Lane B by coordinator
- Owner: @ThunderKhan
- Reviewer: Pending nomination of a distinct human; required before review/integration
- Approval: Coordinator @ThunderKhan explicitly authorized reassignment, existing ticket scope and implementation on 2026-12-07; combined approval/reservation effective in canonical main.
- Blocked by: None
- Branch/base: `leads/LEADS-033-website-audit-probe` on ThunderKhan/vsph-leads; exact base `9bb626b3125117a4ebf135f88cfebdc12852e203`. PR #6 integrated the shared claim; fork main fast-forward verified before branching.
- Risk: High
- Exclusive writable scope: `spikes/m0/website/**` and this ticket file only
- Shared contract: read-only M0 fixture-only interchange v1 in [OWNERSHIP.md](OWNERSHIP.md); no changes to shared contracts.
- Suggested branch: `leads/LEADS-033-website-audit-probe`

## Objective / independently verifiable outcome

Build standalone deterministic HTTP/HTML screening for one explicitly supplied synthetic URL. Produce the existing M0 audit JSON fixture contract with timestamped observations and limitations. Use local fixture HTML and injected network responses; optionally measure browser checks only with isolated test policy and resource limits. No need for LEADS-032 output.

## Required reading

[START](../../START.md), [AGENTS](../../AGENTS.md), [ENGINEERING](../../ENGINEERING.md), [STATE](../../STATE.md), [tracker](README.md), [ownership](OWNERSHIP.md); [Website audit](../08_WEBSITE_AUDIT.md) A-01–A-07 and A-10; [Security](../12_SECURITY.md); [Evaluation](../11_EVALUATION.md). Read relevant installed skill entrypoints. No dependency on another M0 implementation.

## Non-goals and exclusive write scope

No business search, contact extraction, model calls, qualification scoring, production database or production crawler. No form submission, intrusive checks, unsafe network access or root dependency changes.

Create all implementation, local manifests (if needed), fixtures, tests, README and synthetic outputs inside the assigned directory. Do not write to `spikes/m0/runtime/`, sibling spike directories, root manifests, lockfiles, CI, shared configuration, production modules, STATE or tracker. Use your own isolated environment and explicit commands; generated caches and private files stay outside Git. Read other paths only for context. If shared edits are necessary, stop and obtain a separate serialized change. Do not import another spike or require it for tests. Verify changed paths against your branch base before review.

## Acceptance criteria

- [x] Controlled healthy and broken-link fixtures produce correct A-01/A-04/A-07/A-10 statuses and evidence IDs; other checks explicitly not_run when unavailable.
- [x] Blocked/rate-limited or unavailable pages remain distinct from measured defects; bounded redirects/time/bytes and private IPv4/IPv6 destination denial tested using controlled transport. No live crawling merely to pass tests.
- [ ] Output conforms to pre-existing audit fixture contract used by 004; include captured_at UTC, source_url, excerpt/measurement, check_id, status, limitations. Record tool version, latency/resource observations and optional browser checks NOT RUN if unavailable.
- [ ] Standalone fixture run and tests pass on a clean checkout without any other M0 implementation; exact commands and environment recorded.
- [ ] Scoped diff contains only reserved directory and this ticket. Independent human reviewer confirms behavior, safety, evidence and write scope.

## Verification and rollback

Run independently on synthetic URL/HTML fixtures, denied network/redirect, timeout, oversized and malformed page cases. Record exact commands and output; provide one audit JSON fixture consumable later by 006. Revert the scoped commit if necessary; no migration, credential or shared state effects. An unavailable service or permission is BLOCKED/NOT RUN, not a pass. No real prospect data or secrets in public Git.

## Evidence / handoff

## Implementation and Linux evidence — 2026-12-07

- Effective claim: upstream PR #6 merged at `9bb626b3125117a4ebf135f88cfebdc12852e203`; canonical/fork main verified identical before creating the reserved feature branch. No competing active PR/claim identified. Coordinator authorized implementation, scoped fork publication and Windows verification.
- `spikes/m0/website/audit.py`: Python stdlib-only CLI and deterministic Replay boundary; explicit synthetic `.test` HTTP(S) URL, same-origin navigation/redirects, recorded public IP and connected-peer validation, bounded requests/redirects/time/bytes, static HTML observations, timestamped M0 v1 JSON. No networking implementation. `tests/test_audit.py`: 20 tests; synthetic healthy, broken, rate-limited fixtures and byte-identical expected broken output; README and ignore file.
- A-01 recorded reachability; A-04 title/description/H1 heuristic; A-07 bounded labeled same-origin navigation, 404/410 findings; A-10 static enquiry-related links/forms. Blocked, error, unknown and not_run distinct. All other checks explicitly not_run. Fixed simulated capture time from fixture; stable deterministic evidence IDs per fixture. No dependencies or shared contracts changed.
- Decisions: default 3 redirects, 12 requests, simulated 1 s request / 5 s total, 32 KiB response / 128 KiB total body, 5 sampled links, 128 markup depth, 256 KiB CLI fixture cap, max 50 records. These are experiment limits, not production policy. Static markup is not a browser visibility or channel deliverability test; no purchase intent claim.

### Verification (isolated Linux x86_64, Python 3.13.5, Git 2.47.3)

Commands from `spikes/m0/website/` unless noted:

| Command | Actual result |
| --- | --- |
| `python -m unittest discover -s tests -v` before implementation | RED: missing `audit` module; initial collection error, not separately demonstrated behavioral red for every case. |
| Same command initial implementation | PASS: 18/18 in 1.389 s. |
| Same command after author review (enquiry heuristics, parsing depth and strict JSON) | PASS: 20/20 in 1.416 s. |
| Final rerun of same command | PASS: 20/20 in 1.469 s. Includes malformed records, unavailable/blocked pages, private IPv4/IPv6, mixed addresses, peer mismatch, unsafe redirects, redirect cap/loop, timeout, aggregate/request/byte limits, dynamic/hidden markup, enquiry heuristic, deterministic evidence and CLI. |
| `python -m compileall -q audit.py tests` | PASS, no diagnostics. |
| `python audit.py --url https://shop.example.test/ --fixture fixtures/healthy.json` | PASS, 2 replay requests, 20 simulated ms, 228 body bytes; required checks pass. |
| Same CLI with `fixtures/broken.json` | PASS, 2 replay requests, 20 simulated ms, 71 body bytes; A-01 pass, A-04/A-07/A-10 finding. Output byte-identical to `fixtures/expected_broken.json` (`cmp` exit 0). |
| Same CLI with `fixtures/blocked.json` | PASS, 1 replay request, 10 simulated ms, 0 body bytes; A-01 blocked, dependent checks not_run. |
| CLI metrics from final runs | Replay wall time: healthy 0.835 ms, broken 0.736 ms, blocked 0.411 ms (single local observation each, not network latency). 0 live requests by design. |
| `git diff --cached --check` / `git diff --cached --name-only` in isolated spike repository | PASS; eight new implementation/fixture/docs files under reserved subtree; ticket update separately prepared via connector. |
| Shared v1 contract | Structural assertions PASS in standalone tests; actual canonical LEADS-004 Fixture.load invocation pending Windows read-only compatibility check. |
| Windows, full checkout, distinct human review | Pending/NOT RUN by this agent. |
| Live DNS/HTTP/TLS, browser, real network egress/rebinding enforcement, peak RAM, production latency, lint/format/type tooling | NOT RUN; no live transport, no browser or configured lint/type tool. |

The cloud sandbox could not resolve GitHub for a full clone; isolated spike files were executed with no other probe present and transferred via GitHub API. All eight Git blob hashes were matched against the tested files before branch publication; full clean Windows checkout verification remains pending. Skills read: implement, tdd, verification-before-completion, code-review and security-threat-model entrypoints (security spec applied; no separate threat-model deliverable invoked). Author review only; parallel independent review unavailable. No claim of independent approval.

## Next action

Coordinator pulls the published feature branch, confirms exact HEAD and runs standalone Windows tests/CLI/compilation and read-only LEADS-004 fixture-loader compatibility. Return actual terminal output; agent records evidence and addresses defects. Distinct human review/explicit valid governance resolution and upstream integration remain necessary before DONE. After integration reconcile closure and the next authorized claim in one metadata PR, including STATE and ownership as needed. LEADS-034 is not implemented here; LEADS-006 alone joins probes. No paid/live calls, outreach or deployment.
