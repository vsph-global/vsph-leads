# Contact research (TCT-014)

Read-only public business contact evidence from supplied synthetic fixtures. No
live fetch, model call, mailbox verification, outreach or private-data
collection. `extract()` is the conservative M0 034 extractor: only explicitly
labelled, same-host business mailboxes and allowlisted public roles are
supported. Ambiguous, private, guessed, cross-host, hidden or malformed claims
become an unknown record without echoing the value.

## Seam

- `ContactService.run(company_id, ContactRequest)` is idempotent on the request
  ID (the durable job ID) and persists one `contact_runs` row plus supported
  `contacts` and per-source `contact_unknowns`.
- `ContactJobHandler` implements the TCT-011 `JobHandler` protocol, so the
  existing independent worker executes it and every event remains persisted.
- `GET /api/companies/{id}/contacts` is the read model: current supported
  projection, latest-run unknowns, eligibility and `as_of`.

Supported rows dedupe by `(company_id, kind, normalized_value)`: the newest
capture wins, while `first_observed_at` is preserved. Retention is synthetic
only (`O-07` remains unapproved). Unknown is not proof that contacts do not
exist.
