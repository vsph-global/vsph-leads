# LEADS-032 — Independent business discovery feasibility

- Milestone: M0
- Status: DONE
- Proposed lane: B — colleague (login pending)
- Owner: Hardik (owner-authorized local session 2026-12-04; shared tracker claim not yet recorded)
- Reviewer: Hardik (human reviewer; verdict APPROVE 2026-12-04)
- Approval: Owner approved implementation and DONE in session 2026-12-04; branch pushed to origin (branch only, no main merge)
- Blocked by: None
- Branch/base: `leads/LEADS-032-business-discovery-probe` from `ed8b83d`
- Risk: Standard
- Proposed writable scope: `spikes/m0/discovery/**` and this ticket file only
- Shared contract: existing read-only M0 fixture conventions in [OWNERSHIP.md](OWNERSHIP.md); no changes to shared contracts.
- Suggested branch: `leads/LEADS-032-business-discovery-probe`

## Objective / independently verifiable outcome

Build a standalone CLI or script that accepts sector/location or synthetic seed records and returns normalized candidate hints from a recorded permitted-source response. Compare plausible low/no-cost discovery sources on terms, quotas, coverage and data fields; recommend one for owner approval. Implement seed/CSV parsing and normalization, not persistent identity resolution.

## Required reading

[START](../../START.md), [AGENTS](../../AGENTS.md), [ENGINEERING](../../ENGINEERING.md), [STATE](../../STATE.md), [tracker](README.md), [ownership](OWNERSHIP.md); [Discovery](../07_DISCOVERY.md) §§2–4; [Security](../12_SECURITY.md); [Evaluation](../11_EVALUATION.md). Read relevant installed skill entrypoints. No dependency on another M0 implementation.

## Non-goals and exclusive write scope

No website fetching/auditing, contact extraction, model integration, shared database, production source adapter or actual live requests without separate approval.

Create all implementation, local manifests (if needed), fixtures, tests, README and synthetic outputs inside the assigned directory. Do not write to `spikes/m0/runtime/`, sibling spike directories, root manifests, lockfiles, CI, shared configuration, production modules, STATE or tracker. Use your own isolated environment and explicit commands; generated caches and private files stay outside Git. Read other paths only for context. If shared edits are necessary, stop and obtain a separate serialized change. Do not import another spike or require it for tests. Verify changed paths against your branch base before review.

## Acceptance criteria

- [x] Independent synthetic source response yields candidate_id, name, candidate website URL (nullable), source URL/record ID, observed_at UTC and attribution; query or seed input is documented.
- [x] Malformed rows, empty results, blocked/quota outcomes and duplicate input records handled explicitly; no site found is not proof a site is absent; ambiguous identities are not silently merged.
- [x] Source comparison documents permission/license/policy, coverage, quota/cost and gaps; no unsupported free coverage claims. Live-source tests are opt-in, report NOT RUN otherwise.
- [x] Standalone fixture run and tests pass on a clean checkout without any other M0 implementation; exact commands and environment recorded.
- [x] Scoped diff contains only reserved directory and this ticket. Independent human reviewer confirms behavior, safety, evidence and write scope. (Diff scope verified; reviewer approved 2026-12-04.)

## Verification and rollback

Use deterministic synthetic source/CSV fixtures, injected transport and local-only tests. Include malformed, repeated, missing URL, quota and denied-policy cases. Provide candidate JSON fixture and standalone reproduction command. Revert the scoped commit if necessary; no migration, credential or shared state effects. An unavailable service or permission is BLOCKED/NOT RUN, not a pass. No real prospect data or secrets in public Git.

## Evidence / handoff

- Revision: branch `leads/LEADS-032-business-discovery-probe`, base `ed8b83d`; spike commit `9fe9d0e`; this evidence update is a follow-up commit on the same branch. No push, PR or merge performed.
- Deliverables: `spikes/m0/discovery/discovery.py`, `README.md`, `SOURCE_COMPARISON.md`, synthetic fixtures (`recorded_directory_ok/blocked/quota`, `seeds_ok/malformed`, `expected_candidates`) and `tests/test_discovery.py`.
- Environment: Windows, Python 3.12.3, pytest 9.1.1.
- Skills actually read: `.agents/skills/09-engineering/implement/SKILL.md`, `.agents/skills/10-testing/tdd/SKILL.md`.
- Checks (2026-12-04):
  - Red: `python -m pytest spikes/m0/discovery/tests -q` → collection `ModuleNotFoundError` before implementation.
  - Green: `python -m pytest spikes/m0/discovery/tests -q` → **20 passed**.
  - Standalone recorded replay: `python spikes/m0/discovery/discovery.py --fixture spikes/m0/discovery/fixtures/recorded_directory_ok.json --query "precision manufacturers in Pune"` → **PASS**, exit 0, 3 candidates (found/not_discovered/found).
  - Standalone seed import: `python spikes/m0/discovery/discovery.py --seeds spikes/m0/discovery/fixtures/seeds_ok.csv` → **PASS**, exit 0, 3 candidates.
  - Blocked outcome: same CLI with `recorded_directory_blocked.json` → **PASS**, exit 3, explicit `blocked` status.
  - Live source requests: **NOT RUN** by design (synthetic replay only; no credentials, no network calls).
- Behavior notes: malformed rows are listed in `invalid_rows`; exact duplicates in `duplicates_removed`; similar names are never merged; missing website is `not_discovered` (not proof of absence); invalid URL is `invalid_website`; formula-like CSV text stays literal; recorded query mismatch exits 1.
- Limitations: no identity resolution, persistence, pagination, retries or live coverage measurement. Source recommendation (operator seeds baseline; OSM/Overpass as first automated candidate subject to policy review) is input for owner approval, not a decision.
- Independent review: **APPROVED** by Hardik (human reviewer, independent of the agent implementation) on 2026-12-04 for revision `9fe9d0e` / evidence `0887f87`; no findings or requested changes. Scoped diff contains only `spikes/m0/discovery/**` and this ticket file.
- Integration: **Pushed** to `origin` (`vsph-global/vsph-leads`) on 2026-12-04 as branch `leads/LEADS-032-business-discovery-probe` (commit `182cda7`, plus this evidence commit). **No merge to main.** Owner explicitly accepted DONE.
- Tracker/STATE reconciliation remains coordinator-owned; no shared claim was recorded in this session.
- Next authorized action: none on this ticket. LEADS-006 performs the later cross-probe integration; this ticket does not.
