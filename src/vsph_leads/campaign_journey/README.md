# Campaign journey (TCT-018)

The local campaign service is shared by the CLI and loopback API. It supports side-effect-free preview, revisioned drafts, explicit confirmation, atomic frozen launch and activation, and inspection of persisted runs. The existing durable worker coordinates discovery, identity resolution, HTTP screening, optional browser/adaptive/contact jobs and qualification. Child ownership, reservations, attempts and evidence references are campaign-scoped. Ranking uses the qualification rubric over the immutable assessments belonging to the run, not later assessments of those companies.

## Reproducible synthetic demo

From the repository root after dependency installation and frontend build:

```powershell
$db = Join-Path $env:TEMP ("vsph-campaign-demo-" + [guid]::NewGuid() + ".sqlite3")
$config = "tests/features/campaign-journey/fixtures/campaign-demo.json"
uv run vsph-leads --db $db init
uv run vsph-leads --db $db campaign preview $config
$draft = uv run vsph-leads --db $db campaign save $config | ConvertFrom-Json
$run = uv run vsph-leads --db $db campaign launch $draft.id --revision $draft.revision --request-id demo-1 --confirm | ConvertFrom-Json
```

In another terminal, using the same database path, start `uv run vsph-leads --db <db-path> run-worker`. Inspect with `uv run vsph-leads --db $db campaign status $run.id` and `uv run vsph-leads --db $db campaign events $run.id --after 0`. Stop the worker with Ctrl+C. For direct launch, use `campaign launch-skill $config --request-id demo-2 --confirm`. For the UI, run `uv run vsph-leads --db $db serve` and open http://127.0.0.1:8765; use Campaigns or the Discover skill launcher to configure, preview, save, confirm, monitor and inspect evidence. Use a fresh demo database and unique request IDs for independent demonstrations.

Expected demo results (asserted by the passing automated public workflow tests): five recorded rows resolve to four candidates; Lumen qualifies, Cedar is rejected, and Sable and Quartz are inconclusive. With a target of three opportunities the queue is exhausted before the target is reached. No real company or model endpoint is contacted. Provider names select mock replay. Exact usage and stop reasons must come from the persisted run.

## Public interfaces

All campaign routes are under `/api/campaigns`: POST preview, POST/GET drafts, GET/PUT drafts/{draft_id}, POST drafts/{draft_id}/launch, POST launch, GET runs, GET runs/{run_id}, POST runs/{run_id}/cancel, GET runs/{run_id}/event-page and GET runs/{run_id}/events. The event stream uses persisted sequence IDs and accepts Last-Event-ID or after. Preview and draft editing never dispatch research. Mutating routes retain existing local-origin and CSRF protections. The UI reconnects to persisted state and uses scoped evidence references.

## Verification and acceptance

Run once from the Windows worktree:

```powershell
& .\tests\features\campaign-journey\verify.ps1
```

The script checks upstream ancestry, installs locked dependencies, builds/typechecks the frontend, runs the complete pytest suite (including campaign public API/CLI and browser UI tests), and checks diffs. The UI test needs installed Playwright Chromium and built frontend; review skips rather than treating them as passes.

Owner-reported verification at exact tested revision `daf8d29c98100765590d5af3352a3566899b4248`: focused Chromium UI acceptance passed in 12.77 s; consolidated verification passed with 340 tests, 0 failures, 1 skip (Windows symlink creation unavailable), and 1 Starlette/AnyIO deprecation warning in 213.50 s. Locked installs, typecheck, production build, upstream ancestry and all three diff checks passed. The verification was performed on the owner's Windows worktree, not in the connector-only implementation environment. Manual visual acceptance, full documentation review and independent review remain outstanding.

Migration 0014_campaign_browser is included. Cancellation is cooperative for work already in flight; ambiguous effects retain conservative charges and are not blindly replayed. Unexpected corrupted ownership/ledger state can require operator intervention. Optional stage denial/failure records a reason and qualifies from available evidence without fabricating missing results. Scope is synthetic only: no live sourcing, paid calls, outreach, deployment or production execution. TCT-015's owner-directed closure for its already-integrated synthetic scope is recorded in the TCT-015 ticket on this branch; it takes effect in the upstream record when this PR merges. The owner has separately directed TCT-018 closure at the exact verified synthetic application revision; this narrow acceptance and its remaining review limitations are recorded in the ticket. Status is DONE (on merge), not an independent review or a completed merge.

Suggested PR title: TCT-018: Implement the complete synthetic campaign journey. In the PR, describe shared service/worker integration, atomic launch, bounded budgets and recovery, immutable ranked results, CLI/API/SSE/UI, migration, and negative and end-to-end tests. Attach actual verification output and revision, state any skips/failures, and retain the owner-directed exact-revision closure record and unperformed-review limitations for the human maintainer.
