# Review collections (TCT-017)

Human review of qualified opportunities: save/unsave membership and
approve/reject/defer with reason, plus a review queue and per-opportunity history.

## Seam

- `ReviewService.save_review(company_id, opportunity_id, ReviewRequest)` records a
  review. Re-submitting the same disposition/reason/operator is idempotent and
  returns the existing row; a different disposition appends history. Reviews never
  change the machine `outcome`/`review_state` of `opportunity_assessments`.
- `get_review` returns the current (latest) review; `list_reviews` returns the
  review queue ordered by `created_at` desc.
- `POST /api/companies/{id}/opportunities/{oid}/review`, `GET .../review` (current),
  `GET .../reviews` (queue). Unknown company/opportunity → 404; missing reason for
  approved/rejected/deferred → 409.

## Scope

Synthetic scope only. Reviews record an operator label; they do not run outreach,
export, or change qualification. Persist across restart via the additive
`0008_review_collections` migration (`opportunity_reviews`).
