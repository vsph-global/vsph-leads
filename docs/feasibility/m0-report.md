# M0 feasibility integration — TCT-001

Date: 2026-12-07. Owner: @ThunderKhan. Status: restricted M0 GO by coordinator (see dated addendum); original report retained as historical evidence.

## Revision, environment and scope

Upstream and fork main were both verified at 46d86046f2f8a236b945de81b0b2cc2e8a15166c; implementation branch tct/TCT-001-m0-integration is based on that commit. Direct Git clone was BLOCKED by sandbox DNS; Windows D: was inaccessible. Executed in an isolated Linux x86_64 sandbox, Python 3.13.5, Git 2.47.3, no new dependencies. Reconstructed exact four producer sources, 16 fixtures (including expected outputs), and all four original producer test files from connector reads; each Git blob hash matched upstream. Implementation and new tests are published using their identical tested blob hashes, respectively defcc03102a6422ef3d492c5991178b300456c7a and af733f9fa419c8acf4ff6742ac87f4710c5d4a4b. This is exact-byte subset verification, not a full clone or Windows run. No shared files, producer code or other ticket scope changes. GitHub comparison of the implementation commit against base confirmed exactly four authorized paths, one commit ahead, zero behind; upstream main still at base at publication. Attempted draft PR to upstream main, GitHub returned HTTP 403 Resource not accessible by integration; branch is published, human must open the single PR. No merge performed.

Producer source blobs: discovery 92be9734a8e0f4a8236df908d6ced64d8ca1461a; runtime e745812866e71d7f5cdebbc68db9bd133d52af36; website 2da4c966a531a92554a2e319090835173288cf7b; contacts b149098616e38e128e55eea03df122a5b29034b2. Original test blobs: runtime 1ff97e970c4c7c47f0429591b9ae3490ddeb0a87; discovery 92860fbb806ab3c2fcb98562304df38bc7d75e34; website b325d10978ef5e1bdea4c27366b63b5e5a65c843; contacts 6927658db7c26ef4106ca4e179b8c8533b1421c2. Implementation commit c28efc6b0e6861cf0a9e37a4d529a6a88a9bff2d contains the tested code blobs; this subsequent report/ticket-only evidence update does not alter executable behavior.

## Historical evidence reconciliation

Historical ticket records and tracker at a1df24f23131595b8b5ea3f0467404991356cab2 remain authoritative for previous acceptance, not new tests.

| Probe | Historical record | Current disposition |
| --- | --- | --- |
| LEADS-004 runtime | PR #5 merged 83dfc5d481b8f3ff40d5abc476da34bc212683c0; historical Linux/Windows 15/15, Windows tested 6ec0b215c8920fe58043dc33d8f6bace77cb64a7; coordinator exception for this revision only | Original expected replay PASS; joined mock recovery PASS. No new independent review claimed. |
| LEADS-032 discovery | PR #3 merged; historical Windows 20/20; record credits Hardik as owner/reviewer. PR review list contains only Copilot quota-failure comment, not submitted independent human approval. | Original expected replay, blocked/quota and seed mapping PASS. Review discrepancy still needs coordinator inspection/acceptance or fixes; previous exceptions do not transfer. |
| LEADS-033 website | PR #7 merged 0212aea81f93c29cd3ccd66c4ac6918a3ca9a9d6; historical Linux/Windows 20/20, Windows tested 61e5989e050ebb906da67c7c9a894d2a3a0644d8; scoped retrospective acceptance exception | Original expected replay, healthy/blocked join PASS; no new independent review claimed. |
| LEADS-034 contacts | Initial PR #10 merged, corrective PR #11 merged at a1df24f23131595b8b5ea3f0467404991356cab2; historic corrective 25/25 Linux, Windows/acceptance outstanding | Corrective source/test blobs match current upstream. Fresh 25/25 PASS including CR-001 non-void self-closing HTML, CR-002 nonfinite JSON, CR-003 table-cell boundaries. Windows and human acceptance outstanding. |

Do not edit or retrospectively mark legacy reviews as complete. Resolve remaining human decisions in this implementation PR.

## Integration design

The adapter invokes the four unchanged public CLIs as subprocesses, using checked-in synthetic fixtures and temporary directories for seed CSV, audit JSON and runtime checkpoints. No shell interpolation or external fetch. Existing discovery fixture describes Acme/Bharat/Chakan, not Example Shop; it is reproduced independently and must not be falsely joined. An explicit synthetic operator seed maps cand_4013dbdcc4db56d2, Example Shop, https://shop.example.test/ to synthetic-001. The original candidate ID remains in the candidate record and synthetic ID remains in audit, contacts and runtime; both IDs are exposed. Not a general identity resolution algorithm.

The adapter joins audit observations, supported or unknown contact records, and the structured mock assessment. Runtime only receives the existing audit interchange; contact output is attached separately, not inferred by runtime. Preserve original producer documents/statuses; contact provenance matches same-origin candidate page URL and capture timestamp. Validate audit candidate, unique evidence IDs, UTC, source scope, tool scope, evidence reference existence, matching check ID and captured finding status, unknown/reference consistency. A partial runtime cannot publish findings. No conversion from blocked/not_run to finding. Purchase intent unknown, overall outcome inconclusive; no qualification or scoring. A-10 missing static homepage enquiry path can coexist with supported contact evidence on another synthetic page, because scope differs.

## Actual verification

Commands run from reconstructed repository root unless specified:

- PASS: python -B spikes/m0/integration/integration.py (exit 0, 24 child CLI calls; 19 exits 0, two discovery exits 3, two intentional runtime exits 75, one tool-budget exit 1). Four checked-in expected outputs matched by JSON equality. Output contains every child argument, exit and stderr; no generated state committed.
- PASS: from spikes/m0/integration, python -m unittest discover -s tests -v, 10/10; first tracer test before implementation failed with ModuleNotFoundError, then passed.
- PASS: from spikes/m0/integration, python -m compileall -q integration.py tests.
- PASS: from spikes/m0/contacts, python -B -m unittest discover -s tests -v, 25/25 in 12.830 s, original upstream test file verified.
- PASS: from spikes/m0/runtime, python -B -m unittest discover -s tests -v, 15/15 in 35.457 s; original test blob verified.
- PASS: from spikes/m0/discovery, python -B -m pytest tests -q, 20/20 in 0.10 s (pytest 9.0.2); original test and both seed CSV blobs verified.
- PASS: from spikes/m0/website, python -B -m unittest discover -s tests -v, 20/20 in 1.894 s; original test blob verified.
- Total fresh tests: 90/90 (80 original + 10 integration); complete original fixture regression suites passed. Full checkout and Windows verification NOT RUN. No configured formatter/lint/type checks applied; these remain NOT RUN.

Public CLI replay: original discovery fixture returned three candidates (one not_discovered); blocked and quota replay returned explicit status and zero candidates, exit 3. Original runtime fixture returned e-mobile finding and e-blocked unknown, 4 mock decisions, 3 fake tools. Original broken audit and positive contact output matched expected JSON. Contacts missing and ambiguous remained unknown.

| Paired fixture | Audit statuses | Contact statuses | B0 deterministic findings | A1 mock findings (both provider labels) |
| --- | --- | --- | --- | --- |
| Healthy | 4 pass, 10 not_run | 1 unknown | 0 | 0 |
| Broken | 1 pass, 3 finding, 10 not_run | 3 supported | 3 | 3 |
| Blocked | 1 blocked, 13 not_run | 1 unknown | 0 | 0 |

Each of six complete mock paths: 4 model calls (scripted), 3 fake tool calls, zero paid requests; all findings shared with B0, zero mock-only and zero baseline-only. Broken finding IDs e-a-04-02, e-a-07-03, e-a-10-04. B0 needs zero model calls; mock adds no finding value on this corpus. This is replay parity, not evidence of adaptive model quality or real lead accuracy. Budget-limited broken run: 2 scripted decisions, 1 fake tool, exit 1, tool_budget_exhausted, no runtime findings and 3 baseline-only findings. Audit evidence remains intact; uncaptured runtime observations are not_run. Both interruptions at third tool (--interrupt-before-commit and --interrupt-after-tool) exited 75, resumed to exact uninterrupted assessment and terminal replay returned identical assessment. No real crash or concurrent writer test.

Negative tests cover mismatched candidate/name/site, duplicate or cross-site audit IDs, fabricated/uncaptured/wrong-check/blocked/pass finding refs, unknown status mutation/removal, contact provenance and unknown carrying a value, missing/ambiguous discovery, partial state and cross-candidate tool result.

## Measurements and limitations

Actual one run via /usr/bin/time -v python -B spikes/m0/integration/integration.py: wall 23.92 s; user CPU 31.03 s, system CPU 3.70 s; maximum resident set size reported 97,432 KiB (not aggregate concurrent RAM or target Windows hardware). Audit replay wall times from producer stderr: healthy 1.041 ms, broken 1.004 ms, blocked 0.551 ms. Simulated elapsed time 20/20/10 ms, simulated response bytes 228/71/0, synthetic requests 2/2/1, live requests 0. These are not website latency measurements. Zero actual provider requests or paid calls in fixture replay; no API billing claim beyond this run.

NOT RUN: actual OpenAI/Ollama inference and tool-call reliability, model token usage, real provider latency/cost, local model memory on target hardware, representative site/source quality or coverage, allowed live-source quota, real DNS/redirect/browser validation, network throughput, deliverability, production security/load/recovery. No approved provider or source. No generalizability or conversion claim; one synthetic identity and three paired scenarios are not a representative dataset.

## Proposed source-adapter contract (not a frozen shared interface)

Request: source_id, normalized query, optional locality/category filters, cursor, bounded result/request/time budgets, authorized policy/version and explicit credential configuration where permitted. Return versioned result status (ok/empty/partial/blocked/quota_exhausted/policy_denied/error/unknown), candidate records with stable source-qualified ID, original name, website URL or null and explicit website status, source URL, UTC observation time and attribution, rejected rows and duplicates, limitations, optional next cursor, quota/attempt metadata. Empty or not_discovered is not proof of absence. Preserve partial results and denied states. Do not conflate source failures with website findings. Do not silently retry around policy denial, switch source, bypass quotas or merge similar companies. License/attribution, terms, retention, privacy, explicit permission, bounded network and cost enforcement are prerequisites to live use. Manual seeds remain the deterministic starting point; evaluate licensed OSM/Overpass only with license, fair-use and coverage review; do not use public Nominatim for bulk discovery. No provider substitution or new source implementation.

## Security, review and remaining risk

Fixture-only boundary is deliberate; subprocess argv fixed, no shell, no arbitrary action, no secrets, no network/SMTP. Same-origin validation and evidence reference integrity are exercised, not a production schema/security boundary. The join trusts actual producer documents for excerpt extraction and supplied contact content; it validates references, not independent proof of ownership/authenticity or arbitrary untrusted JSON. It does not re-extract contacts or support multi-company or cross-run deduplication. Temporary checkpoint recovery proves local deterministic replay only; no concurrent writes, process crashes, or persistent deployment tested. The joined report is read-only research, not authorization to contact anyone.

Self-review against standards and ticket found scope isolation and fixture parity; no independent sub-agent or human review available. Windows verification, legacy review discrepancy and explicit coordinator risk decision/acceptance are open. Code-review skill's two independent sub-agent reviews could not be executed; do not count self-review as independent.

Skills read/applied: repository implement, tdd (tests.md and mocking.md), verification-before-completion; code-review read and self-review axes applied without sub-agents. Bootstrap and relevant specs followed; source-adapter contract is a proposal only.

## Windows verification (from isolated worktree)

First check git worktree list and branch list from D:\Projects\vsph-leads. Fetch origin, create new worktree tracking origin/tct/TCT-001-m0-integration only if proposed path and local branch are unused. Do not switch the main checkout. From new worktree root:

```powershell
python --version
python -B spikes/m0/integration/integration.py
Push-Location spikes/m0/integration
python -B -m unittest discover -s tests -v
Pop-Location
Push-Location spikes/m0/runtime
python -B -m unittest discover -s tests -v
Pop-Location
python -B -m pytest spikes/m0/discovery/tests -q
Push-Location spikes/m0/website
python -B -m unittest discover -s tests -v
Pop-Location
Push-Location spikes/m0/contacts
python -B -m unittest discover -s tests -v
Pop-Location
git diff --check 46d86046f2f8a236b945de81b0b2cc2e8a15166c...HEAD
git diff --name-only 46d86046f2f8a236b945de81b0b2cc2e8a15166c...HEAD
git status --short
```

Use existing approved pytest environment for discovery; stop on unexpected nonzero exit. Record exact HEAD and output. No live calls required.

## Recommendation

GO for continued review of synthetic feasibility evidence only. NO-GO for production application gate at this revision: Windows verification and human acceptance remain incomplete, legacy review gaps unresolved, actual providers/sources unmeasured. The final M0 decision belongs to the coordinator. Do not mark DONE or begin production on this report alone.

## Coordinator acceptance addendum — 2026-12-07

At accepted upstream/fork revision `15fa8de3a3527906f7ef77348000b96741ac5678`, @ThunderKhan explicitly authorized a **restricted M0 GO** for the local-only synthetic production foundation, including TCT-003. The coordinator accepted the recorded Linux and prior-session Windows synthetic verification evidence, resolved LEADS-032's historical review discrepancy by exact-revision narrow coordinator risk acceptance (not independent human approval), and accepted LEADS-034's corrective implementation. The TCT-001 integration code/test blobs in the Windows-tested revision `7b063842e66001270bbcf6960bd56bfaaabf6e6a` and current upstream match (defcc03102a6422ef3d492c5991178b300456c7a and af733f9fa419c8acf4ff6742ac87f4710c5d4a4b). Prior-session Windows results accepted by the coordinator: runtime 15/15, discovery 20/20, website 20/20, contacts 25/25, integration 10/10 (90/90). No new Windows run or independent review is claimed here. PR #13 remains historically merged with no submitted review or discussion. This addendum reconciles the earlier report without falsifying its original observations.

Authorized: synthetic manual seeds, local persistence, local CLI/API/UI, and isolated synthetic verification. NOT authorized: live discovery, paid model calls, actual prospect data collection, external data transfer, outreach or deployment. Actual source/provider quality, cost/latency, inference memory and live-source approval remain NOT RUN/unresolved and must be addressed at the appropriate later gate. The coordinator explicitly authorized this narrowly scoped historical metadata reconciliation inside the TCT-003 implementation PR; no separate status PR. No blanket risk waiver for new production code.
