# LEADS-034 — Independent business contact research feasibility

- Milestone: M0
- Status: IN_PROGRESS (initial implementation merged in PR #10; corrective verification and acceptance pending)
- Lane: A — reassigned from proposed Lane B by coordinator on 2026-12-07
- Owner: @ThunderKhan
- Reviewer: Coordinator acceptance pending under the canonical single-PR workflow (standard isolated work); no distinct human review performed or credited. If risk classification changes, apply the appropriate review requirement.
- Approval: On 2026-12-07, verified coordinator @ThunderKhan explicitly authorized existing ticket scope, reassignment to Lane A, claim, implementation and scoped fork publication. DRAFT → READY → IN_PROGRESS in one metadata change; no implementation before effective canonical claim.
- Blocked by: None
- Branch/base: `leads/LEADS-034-contact-research-probe` on ThunderKhan/vsph-leads; exact implementation base `345f3278c81e270358b3e1f99c10eb911bffb373` (canonical effective claim, PR #8).
- Risk: Standard
- Exclusive writable scope: `spikes/m0/contacts/**` and this ticket file only
- Shared contract: read-only M0 fixture-only interchange v1 in [OWNERSHIP.md](OWNERSHIP.md); no changes to shared contracts.
- Suggested branch: `leads/LEADS-034-contact-research-probe`

## Objective / independently verifiable outcome

Build a standalone extractor accepting a synthetic company ID and supplied fictional public contact/about page text or HTML. Return official enquiry channels and public professional roles, with evidence, relevance and uncertainty. Rank using simple explicit role rules. No need for discovery or audit outputs.

## Required reading

[START](../../START.md), [AGENTS](../../AGENTS.md), [ENGINEERING](../../ENGINEERING.md), [STATE](../../STATE.md), [tracker](README.md), [ownership](OWNERSHIP.md); [Discovery](../07_DISCOVERY.md) contact research; [Security](../12_SECURITY.md) §§3–5; [Data](../10_DATA.md); [Evaluation](../11_EVALUATION.md). Read relevant installed skill entrypoints. No dependency on another M0 implementation.

## Non-goals and exclusive write scope

No fetching live sites, guessed emails, SMTP verification, private personal details, profile scraping, outreach, model calls, shared storage, production ranking policy or shared dependency changes.

Create all implementation, local manifests (if needed), fixtures, tests, README and synthetic outputs inside the assigned directory. Do not write to `spikes/m0/runtime/`, sibling spike directories, root manifests, lockfiles, CI, shared configuration, production modules, STATE or tracker. Use your own isolated environment and explicit commands; generated caches and private files stay outside Git. Read other paths only for context. If shared edits are necessary, stop and obtain a separate serialized change. Do not import another spike or require it for tests. Verify changed paths against your branch base before review.

## Acceptance criteria

- [x] Fixture returns source-backed official business enquiry channels and relevant roles with candidate_id, source URL, captured_at UTC, evidence excerpt, channel/role and documented relevance reason.
- [x] Duplicates normalized without combining unrelated companies; missing or ambiguous contact is explicit unknown; unrelated, private or unsupported contact values excluded; no guessed email.
- [x] Output synthetic contact JSON fixture, reproducible tests and review note on data minimization, source restrictions and retention decisions still required.
- [x] Standalone fixture run and tests pass on a clean checkout without any other M0 implementation; exact commands and environment recorded.
- [ ] Scoped diff contains only reserved directory and this ticket. Independent human reviewer confirms behavior, safety, evidence and write scope.

## Verification and rollback

Test controlled contact/about fixtures with relevant roles, duplicates, unrelated business, no contact, misleading text and private/guessed values. Record commands, output and limitations; no external requests required. Revert the scoped commit if necessary; no migration, credential or shared state effects. An unavailable service or permission is BLOCKED/NOT RUN, not a pass. No real prospect data or secrets in public Git.

## Evidence / handoff

Historical claim metadata is retained for provenance; the current [single-PR workflow](README.md#single-pr-workflow) supersedes administrative prerequisites and stale review boilerplate. Coordinator acceptance is not independent review.

### Implementation and Linux verification — 2026-12-07

- Effective claim: upstream PR #8 merged at `345f3278c81e270358b3e1f99c10eb911bffb373`; verified squash tree equals final metadata PR tree. Canonical and fork main synchronized with non-force fast-forward before implementation. No competing claim/branch/open PR found at start. During testing fork main advanced independently to `ff0804598ec4753f212a5e6d096959066097f570` (governance-only changes, including this ticket); preserved without reset or inclusion. This feature branch uses canonical main, not the fork-only revision. Reconcile overlapping ticket metadata against actual upstream before implementation PR integration if that governance change lands.
- Standalone Python standard-library extractor and CLI (`spikes/m0/contacts/contacts.py`), 20 regression tests, three input fixtures and literal expected positive output, README and ignore file. No cross-probe imports or root dependency changes.
- Explicit candidate/company attribution and exact-origin synthetic .test sources; complete labelled text lines/static HTML blocks; generic same-host role mailboxes and allowlisted professional role titles only. Deterministic ranking, deduplication and provenance, explicit unknown with rejected values omitted; unknown can coexist with supported evidence. No live networking, mailto target inference, private names, phones or form channels. Source associations and timestamps supplied by fixtures; no authentication, CSS visibility, deliverability, freshness, purchase intent or production recall claim.
- Limits: 256 KiB fixture and aggregate content, 32 KiB per page, 16 pages, 64 nested tags, 512 text blocks per page; malformed nesting and duplicate JSON keys rejected. Ranking and input grammar are experimental decisions, not production policy. Privacy/retention decisions remain open.
- M0 v1 JSON shape: schema_version, candidate_id, contacts; supported channel/role, source_url, captured_at, excerpt, relevance_reason, limitations; explicit unknown with no contact value. Unknown without matching source uses supplied target URL/time with explicit metadata limitation. Shared contract unchanged. LEADS-006 owns integration.

| Check | Actual result |
| --- | --- |
| Initial `python -m unittest discover -s tests -v` | RED missing module; first positive test passed after implementation. |
| Behavioral red/green | Unknown provenance changed with page order (failed then fixed); hidden inline element split a misleading guessed label into apparent supported evidence (failed then fixed). Both retained as regression tests. |
| Final `python -m unittest discover -s tests -v` | PASS 20/20 in 5.165 s; clean isolated Git clone rerun PASS 20/20 in 4.900 s. |
| `python -m compileall -q contacts.py tests` | PASS, no diagnostics; clean isolated clone also passed. |
| `python contacts.py --fixture fixtures/positive.json` | PASS: owner, marketing manager, sales@shop.example.test; 3 supported rows, duplicate removed. |
| Same CLI with `fixtures/ambiguous.json` | PASS: 1 unknown; no channel/role returned. |
| Same CLI with `fixtures/missing.json` | PASS: 1 unknown; no channel/role returned. |
| Read-only Python structural verification of all three CLI outputs | PASS: required M0 v1 fields, UTC timestamps, status/value separation, deterministic repeated bytes (3/3); positive output equals checked-in expected JSON object. |
| `git diff --cached --check`, `git diff --cached --name-only` in isolated spike repo | PASS; eight implementation/fixture/docs paths under reserved subtree. Clean isolated Git clone initial/final working trees clean. |
| Windows, distinct human review | Pending/NOT RUN by this agent. |
| Real-world parsing quality, live source permissions, network/browser/SMTP/model checks, peak RAM, configured lint/format/static type checks, full cross-probe integration | NOT RUN; no such production capability claimed. |

Linux environment: Python 3.13.5, Git 2.47.3. Direct GitHub clone could not resolve host; an isolated local Git snapshot containing only the eight spike files was tested, including clean clone verification. Exact Git blob hashes matched when transferred to the fork via connector before publication. Full repository checkout verification remains for Windows. Skills read: implement, tdd, python-type-safety, code-review and verification-before-completion. Author review only; distinct sub-agent or human review not available. No independent approval credited.

### Synchronization for review — 2026-12-07

- Merge preparation uses canonical PR #9 revision `84f4bc412a4b2982ff16b43cca2720cb15f91977` and published implementation `57d865a8d727f5a8f9b0c97ca67a00c814a808ee` as parents; all eight contact probe blobs are preserved unchanged. Ticket metadata is reconciled to the single-PR workflow. Windows verification and coordinator acceptance are still pending; no tests were rerun for this metadata-only reconciliation.
- Coordinator directed the next ticket LEADS-006 to Lane A (@ThunderKhan); implementation/active reservation must wait for accepted and integrated prerequisites, including LEADS-032 review discrepancy resolution. No separate administrative PR or claim is required.

- Draft PR creation attempted after synchronization; GitHub returned HTTP 403 (integration lacks permission). Coordinator can open the single implementation PR manually from the published branch. No upstream merge or closure claimed.

### Next action

Coordinator executes Windows commands against the synchronized implementation branch and supplies terminal output; record actual evidence without modifying tested implementation. Apply canonical single-PR acceptance rules and record DONE (on merge) only after required verification and explicit acceptance in this same PR. LEADS-006 remains gated on all prerequisite acceptance/integration. No live or paid calls, real prospect data, outreach or deployment.

### Post-merge corrective review — 2026-12-07

- Initial implementation integrated in upstream PR #10 at `ecc1dac72a27011a64d58fda3f0b4cad1d8bf336`. This does not establish Windows verification or coordinator acceptance of the corrected revision.
- Coordinator explicitly authorized a separate corrective branch `leads/LEADS-034-review-fixes` from that merged revision for CR-001 through CR-003. No direct main changes or successor implementation.
- CR-001: strict fixture parser rejects self-closing non-void tags, including hidden divs and script tags; valid self-closing void elements still accepted.
- CR-002: CLI rejects NaN and positive/negative Infinity via JSON parse_constant; exit 2, no stdout.
- CR-003: conservative table boundaries separate cells, rows, headers and other table blocks. Complete evidence inside one cell remains eligible; no cross-cell inference. This deliberate choice favors evidence precision over recall.
- Public seams: existing extract(document) and CLI. Five added test methods; original tests and fixtures unchanged.
- Fresh Linux Python 3.13.5 verification used reconstructed files whose baseline source, tests and four fixture Git blob hashes match canonical main. Full repository clone unavailable (DNS). Baseline suite 20/20 passed (5.047 s). For each correction, focused tests were run before and after: CR-001 red 3 failed subcases, green 2/2 methods; CR-002 red 3 failed subcases, green 1/1; CR-003 red 4 failed cases, green 2/2. Final `python -m unittest discover -s tests -v`: 25/25 passed (7.611 s). Compilation, repeated-byte determinism of all three CLI fixtures, expected positive JSON equality and scoped code diff whitespace check passed. Tested source blob `b149098616e38e128e55eea03df122a5b29034b2`, test blob `6927658db7c26ef4106ca4e179b8c8533b1421c2`.
- No dependencies, shared contract, fixture or producer changes. No network/model/SMTP calls by the probe. Windows verification, distinct human review, coordinator acceptance and corrective merge remain pending; no live or production feasibility claimed.
- Next: coordinator pulls corrective branch, runs suite and reviews diff; record actual evidence and acceptance before closure. LEADS-006 remains gated on accepted prerequisites including LEADS-032 review discrepancy.
