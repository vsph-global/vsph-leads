# TCT-016 Overview — integration boundary

Feature-local work, not yet wired into the production app. No shared writer slot was taken.

## Read contract

GET /api/overview returns exact workspace-wide distinct company and audit/run status counts, up to eight recent companies, eight active runs and eight terminal runs. Captured evidence counts distinct companies with a measured-fixture HTTP observation or a stored browser capture. It does not count unmeasured HTTP rows as captured evidence. Audit attempts count every persisted HTTP/browser audit, including blocked/error. Run counts are based on runs.status, not jobs, durations or event guesses. Recent activity is the maximum recorded source, seed or audit timestamp, with company ID tie-break. Run ordering is updated_at descending, ID ascending. Counts and membership share a SQLite read transaction; accepted detail reads use separate short transactions, with a separate timestamp. No qualification or contact metrics. Unknown is null for missing audit records/times.

## Serialized integration work still required

After TCT-014 releases the shared-write slot and current upstream is synchronized:

1. In app.py, import OverviewService and the feature router; construct app.state.overview using the existing engine, discovery, audit and browser_audit services, and register the router before the static mount. Use the existing Host/Origin middleware and error handling.
2. Register the Overview surface in the existing React entry point/shell. Preserve root Discover deep links (company, q, offset) and session comparison selection. A query-based view selector is compatible with the same-origin static root. Browser history must restore the intended surface.
3. Wire OverviewNavigation callbacks to existing contextual CompanyProfile and DurableRunSection. Existing profile starts on Overview and durable run selection is internal; a minimal coordinated initial-section/initial-run handoff is needed. Do not duplicate the run monitor. Validate the exact company/run relationship and preserve existing explicit mutation confirmations.
4. Execute feature-local tests and add integrated API/Host/Origin, navigation, browser, narrow layout, focus, invalid-response and security regression checks. Capture desktop and narrow screenshots and inspect them. Test the actual built app and complete the synthetic demo sequence.

This is not a complete vertical slice, not a demo-ready application, and not accepted. Feature tests, frontend build and browser verification have not run in the connector-only session.
