# Durable run seam

One saved draft, one confirmed job, one deterministic local handler. The API process only writes drafts/runs/events; `vsph-leads run-worker` is a separate process that leases and executes jobs from the same SQLite file.

## Invariants

- A draft freezes `RunConfig` (handler, skill version, synthetic target, fixture, request limit, budget). Nothing rewrites it after insert.
- IDs are deterministic: draft from the canonical request body, `run_id = uuid5(draft_id, request_id)`, `job_id = uuid5(run_id)`. Repeated saves/starts return the existing row.
- Job writes are fenced by `lease_owner` + `fencing_token`. A worker that lost its lease gets `StaleLease` and stops writing.
- `run_events` is append-only with a per-run `sequence`; `last_sequence` is the reconnect cursor for SSE (`?after=` or `Last-Event-ID`).
- Terminal run/job states are immutable; cancel is cooperative and recorded as `stop_reason=cancelled_by_user`.
- An expired lease becomes `recoverable`; the next lease increments `attempt`/`fencing_token` and replays the persisted checkpoint.

## Handler seam

`jobs.JobHandler` is the extension point. `AuditJobHandler` is the only registered handler (`synthetic_http_audit_v1`) and wraps `AuditService.run` with no network or model call. A new handler must be deterministic, idempotent on `job_id`, and return `JobResult`; map its outcome in `worker.py` instead of inventing progress.

`contracts.py` holds the reusable `Checkpoint`, `JobResult`, `BudgetLimits`/`BudgetUsage`, run/job/event read models and terminal sets.

## Limits

- Synthetic fixture targets only; `RunConfig` validation rejects other companies/fixtures.
- No job requeue API. Recovery happens when a worker reconciles an expired lease; a worker must be running for queued work to execute.
- One job per run (`UNIQUE(run_id)`); this is not a multi-step adaptive agent.
