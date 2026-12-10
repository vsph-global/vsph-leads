# TCT-019 — Feature-local export implementation

**Status:** integration candidate for TCT-018 merge `ee3a69c02ea4303ec05997812878010062946b5f` (PR #30). The three shared registrations are included in this feature branch. Full repository and browser runtime are not verified in the connector/sandbox session.

## Contract

`ExportService.preview(ExportRequest)` resolves the latest distinct persisted assessments (qualification ranking for filters, caller order for explicit IDs). `generate(ExportConfirmation)` resolves the same selection again and compares the SHA-256 digest of the versioned selection and exact allowlisted record projection. No persisted preview, schema change, write transaction, provider call, research or outreach. Selection and evidence are read within a single SQLite read transaction. The managed artifact reader checks browser artifact bytes by trusted metadata; filesystem availability can change independently of SQLite. No screenshot bytes are exported. The JSON export timestamp is generated at serialization and is excluded from the preview digest.

- API feature-local router: `POST /api/exports/preview`, `POST /api/exports/generate`. Both require the existing local Host/Origin/CSRF protection when registered in the app. Preview returns the selected records, counts, order, limits, schema version, digest and timestamp. Generate returns actual bytes with a constant filename and no-store headers. Empty/unknown selection rejects. Stale confirmation rejects with HTTP 409.
- Strict request: `selection_mode` = `selected` plus nonempty unique `opportunity_ids` (max 50), or `filtered` plus explicit `filters` (`company_id`, `outcome`, `human_review`, `saved`; null means no restriction). Empty filter object is an explicit all-record selection, rejected if over limit. `format` is `csv` or `json`; `include_contacts` defaults false. Confirmation repeats the exact request with `preview_digest`, `confirmed: true`, and `contacts_confirmed` equal to the include flag.
- Current human decision is the latest approved/rejected/deferred event scoped by company/opportunity. Membership is independently the latest saved/unsaved event. No decision = pending; no membership = not saved. Event IDs/timestamps are included, not reason or operator. Decisions are opportunity-level, not assessment-specific approval.
- The selected immutable assessment supplies score, outcome, factors, gates and evidence references. Current company profile supplies optional website/location fields. No rescoring. Evidence ownership mismatch or dangling factor/gate links rejects; missing/changed historical evidence and unavailable artifacts are explicitly reported, never replaced by newer findings. Raw observations/notes and arbitrary limitation text are omitted; controlled qualification limitations and rationale are preserved where allowlisted. URL credentials and unsafe URLs are omitted; query/fragment stripped and disclosed. The business name/location are allowed fields: arbitrary secrets pasted by an operator into permitted identity fields cannot be universally detected. Synthetic-only policy remains enforced.
- Contact records are eligible only if referenced by the selected assessment, their stored provenance matches, and they satisfy the existing fixture role/mailbox policy. TCT-018 run-scoped observations resolve from `contact_run_snapshots` using immutable observation IDs, never the current merged contact view. Legacy unscoped assessment references resolve from the existing current tables with provenance checks. No guessed, ambiguous or private values; no raw excerpts. `contacts: null` means excluded; `[]` means included but none supported. Newly researched contacts outside the historical assessment are not automatically substituted. TCT-014 currently supports public role labels and same-host business role mailboxes, not phone records. No claim of deliverability, buying intent or legal approval.
- Limits: 50 opportunities, 256 evidence refs and 100 contact records per opportunity, 512 KiB stored JSON per assessment/evidence payload, 4 MiB preview/export, 64 MiB total managed artifact bytes verified per operation. SQL result cardinality is bounded; database-side ranking may scan existing history. No external network fetch.

## CSV / JSON

CSV stable column order is `CSV_COLUMNS` in `serialization.py`. It includes flat identities, classification, scores, separate human decision and membership, provenance, versions, contact availability, contact policy and limitations. Multi-value evidence/contact/limitations cells are compact JSON. `\N` denotes unknown/excluded; literal leading backslash is doubled. Empty strings and numeric zero remain distinct. CSV uses UTF-8 BOM, standard quoting, CRLF and an apostrophe marker for potentially dangerous textual prefixes (including whitespace/control and full-width formula variants). Numeric fields remain numeric. A phone-like `+91…` value is represented as text without changing the underlying digits. This mitigates formula interpretation on initial import; re-saving/re-importing with spreadsheet applications that discard text markers is not guaranteed safe. JSON has `schema_version: 1`, `selection`, `records`, `exported_at`; nested evidence and factor links, explicit nulls and review IDs preserved. JSON is the lossless representation for machine consumption of the allowlisted fields.

## Serialized shared integration (same ticket, TCT-018 merged)

`src/vsph_leads/app.py` imports `review_export.router.router` as `export_router` and `ExportService`, constructs `app.state.review_export = ExportService(engine, app.state.browser_audit.storage)` after the browser service is initialized, and registers `app.include_router(export_router)` with existing routers before SPA fallback routes. Existing middleware is preserved.

`src/vsph_leads/cli.py` imports `register` and `run` from `review_export.cli` as `register_export` / `run_export` and calls `register_export(commands)` at parser setup. In the initialized engine branch before other command dispatch, `if args.command == 'export': return run_export(args, engine, args.db)`. Engine disposal remains in the existing `finally`. No duplicated selection or serialization logic.

`frontend/src/company-profile/CompanyProfile.tsx` imports `ExportPanel` from `../review-export/ExportPanel` and renders it beside the existing `ReviewSection` for `section === 'Review'`, passing `companyId={company.id}`. Optional `selectedOpportunityIds` can be supplied from a future compatible Discover selection; TCT-018 can supply stored opportunity IDs without campaign-specific dependencies. No duplicate browser.

## Verification and Windows demo (pending real checkout)

```powershell
uv sync --locked --extra test
uv run playwright install chromium
npm --prefix frontend ci
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pytest -q tests/features/review-export
uv run pytest -q
```

The registered integration tests use actual synthetic seed, HTTP audit, fixture contact research, qualification, review, preview, generation, CSV/JSON parsing and stale confirmation, plus CLI/API parity and exclusive file output. The browser test covers keyboard opening, preview, actual CSV/JSON download, narrow and desktop screenshots, contact confirmation and focus restoration. A service regression exercises immutable campaign observation IDs, live contact changes and missing snapshots. These new tests are authored, not executed in this session. Use an isolated demo DB:

```powershell
$db = Join-Path $env:TEMP ("vsph-tct019-" + [guid]::NewGuid() + ".sqlite3")
uv run vsph-leads --db $db init
$company = (uv run vsph-leads --db $db import-seed tests/contracts/seed.json | ConvertFrom-Json).business
$audit = uv run vsph-leads --db $db audit-recorded $company.id --fixture broken --confirm | ConvertFrom-Json
$op = uv run vsph-leads --db $db qualify-recorded $company.id --http-audit-id $audit.id --confirm | ConvertFrom-Json
$preview = uv run vsph-leads --db $db export --opportunity-id $op.id --format csv --preview | ConvertFrom-Json
$out = Join-Path $env:TEMP ("vsph-tct019-" + [guid]::NewGuid() + ".csv")
uv run vsph-leads --db $db export --opportunity-id $op.id --format csv --confirm --preview-digest $preview.preview_digest --output $out
Get-Content $out
uv run vsph-leads --db $db serve
```

Use Discover > company > Review to record a human decision and test membership independently. Generate a fixture contact run via the existing Contacts section, re-evaluate stored evidence, choose JSON, explicitly opt in, preview, confirm and download. Change review in another local session and verify stale rejection. Inspect desktop and narrow viewport, keyboard/focus, cancellation, no inference or DB mutation. The CLI uses a temporary file and exclusive hard link; if the filesystem cannot create hard links, generation to an explicit output path fails without silently overwriting. Stdout is supported for caller-managed redirection.

Full app regressions, actual migration chain, Windows, browser/visual evidence, real CLI integration and peer/security/human acceptance remain pending. Do not merge on the basis of the reduced-harness tests alone.
