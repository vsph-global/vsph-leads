# Qualification — provisional synthetic M0 contract

## Read contract

Canonical backend DTO: [OpportunityRead](contracts.py), schema version 1; frontend validates the same wire contract in frontend/src/qualification/api.ts.

- GET /api/opportunities?company_id=...&outcome=qualified&limit=25&offset=0: latest distinct opportunities, qualified first, ordered by lower bound, confidence, evidence recency and stable ID.
- GET /api/opportunities/{id}: latest snapshot; GET /api/opportunities/{id}/assessments: immutable distinct evaluation history.
- POST /api/companies/{company_id}/opportunities: explicit confirmed local evaluation. Accepts only confirmed and selected HTTP/browser/adaptive IDs (nullable). Existing contact records are read automatically. Existing local Host/Origin/CSRF middleware applies. No new research.
- Stable opportunity ID derives from company/service; snapshot ID derives from canonical contents and versions. Identical evaluation returns the original timestamp and snapshot; changed evidence produces a new snapshot. Replaying an old snapshot does not replace the latest distinct snapshot.
- Never evaluated = no opportunity, not zero. Inconclusive/rejected = evaluated, not qualified. Counts of qualification/review must not treat these as buyers. Review starts pending, no review mutations.
- Synthetic fixture association passes only the fixture identity gate; it is not verified production identity. Source URLs are references only. Contact channel existence is not deliverability or purchase intent.

## Experimental rules (not business-approved)

Only measured A-07 public navigation failure and browser A-06 document overflow are provisionally mapped to website modernization; missing site, missing contact path, blocked audit, unmeasured check, metadata and noindex alone do not establish commercial demand. Direct measured fixtures support medium confidence at most; no independent live source or actual model inference.

Weights: improvement need 30, service fit 30, commercial potential 20, contacts 10, evidence quality 10. Single supported material category: 70/80/unknown/unknown/60, weighted interval 51–81 and 70% coverage. Two distinct material categories: 90/90/unknown/unknown/80. Supported public channel: 60 contact factor; channel plus independently supported relevant role: 80. Missing/unsupported/non-applicable factors remain unknown with full 0–100 bounds; fixed denominator. Known factor rationale and evidence IDs are preserved. Commercial potential stays unknown. Failure overrides unknown; only all-pass gates may qualify. High lower >=80; low upper <60; other qualified results review. No score is a probability of sale.

Expected synthetic sample (not human-reviewed/calibrated):
- Aster exact fixture + stored broken HTTP audit: qualified, review, 51–81, no contacts unknown.
- Unresolved seed or Aster blocked audit: inconclusive, no confirmed material problem.
- Aster healthy HTTP + healthy browser: rejected for the selected narrow mapped issue scope, not a claim about site-wide health.
- Aster healthy HTTP + measured browser overflow: qualified (fixture only); corrupt/missing required artifact: inconclusive.
- Prior contact run plus supported channel/role: contact factor known, commercial potential unknown.

## Windows verification and demonstration (not executed in connector session)

From isolated worktree, use existing locked project setup:

    uv sync --locked --extra test
    uv run playwright install chromium
    npm --prefix frontend ci
    npm --prefix frontend run typecheck
    npm --prefix frontend run build
    uv run pytest -q tests/features/qualification
    uv run pytest -q

Use an isolated demo DB, never operator data:

    $db = Join-Path $env:TEMP ("vsph-tct015-" + [guid]::NewGuid() + ".sqlite3")
    uv run vsph-leads --db $db init
    $company = (uv run vsph-leads --db $db import-seed tests/contracts/seed.json | ConvertFrom-Json).business
    $audit = uv run vsph-leads --db $db audit-recorded $company.id --fixture broken --confirm | ConvertFrom-Json
    uv run vsph-leads --db $db qualify-recorded $company.id --http-audit-id $audit.id --confirm
    uv run vsph-leads --db $db opportunities
    uv run vsph-leads --db $db serve

Open http://127.0.0.1:8765, Discover, inspect the ranked opportunity, select the company and its Opportunity section, inspect the evidence and factors. Repeat with a blocked audit, unresolved seed, healthy browser and overflow using the existing Audit controls. Verify keyboard return focus, narrow viewport, desktop, missing artifacts and no external requests. Exact screenshots and full regression results remain pending.

## Integration handoff

TCT-016 can consume GET /api/opportunities with outcome=qualified, and its total counts current distinct research-qualified opportunities. No requirement to consume until serialized integration. TCT-017 consumes stable ID, pending review state and snapshots; TCT-018 calls QualificationService.evaluate with explicit persisted scope. TCT-020 owns business-approved/editable rules; this fixture mapping and rubric are not approved production policy.

Connector-only development: full checkout, locked installation, migrations against real repository, browser and full regressions not executed here. Do not merge until verified and human acceptance recorded.
