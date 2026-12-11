# Local Operations, Distribution and Resource Specification

**Version:** 0.3 | **Status:** Proposed operational model | **Date:** 2026-12-07  
[Index](01_INDEX.md) · [Architecture](05_architecture.md) · [Design](06_design.md)

## 1. Deployment

Windows-first local web application, with Python API and independently executing local worker sharing SQLite and artifacts. CLI invokes the same domain services. Development may run React/Vite separately; packaged application should serve compiled static assets via FastAPI on loopback. Browser tab is a client, not worker owner. Desktop EXE wrapper/installer, hosted SaaS and shared multi-user deployment are deferred.

Proposed commands and ports are illustrative: start.ps1, frontend development at localhost:3000 (or configured port), FastAPI at a separate configured loopback port during development, Ollama at 127.0.0.1:11434. In packaged mode prefer one app URL. Detect occupied ports and show errors; don't kill unrelated processes. Ollama separately installed and managed by operator. No mandatory Docker/Node runtime for eventual static distribution beyond build tools.

## 2. Startup and shutdown behavior

Startup: load nonsecret config, check runtime prerequisites, acquire application/worker lock or detect existing instance, create data directory, apply compatible migrations after backup as appropriate, reconcile stale jobs, check selected source/provider readiness, start API/worker, report status and local URL. Provider unavailable does not necessarily prevent browsing stored results; starting a dependent run should fail preflight clearly.

Shutdown: stop accepting new jobs, signal cancellation/checkpoint, release browser/model resources, flush durable events, release lock. If forced exit or machine power loss occurs, mark stale leases recoverable on restart and reconcile ambiguous calls. Never claim research continues while host is off. Closing browser should not stop worker; restarting UI reconnects event history.

## 3. Configuration and resource profiles

Settings: local data root, ports, provider/model, source registry, timeouts, page/candidate limits, artifact quota, scheduling timezone, retention, log level. Secrets separate in OS store/env. Freeze run configuration; edits affect new runs only. Validate required options and show effective limits before start.

Low-memory default hypothesis: one active campaign, one candidate agent job and one heavy browser/model task at a time, HTTP-first screening, short bounded context, small optional local quantized model, no mandatory full Lighthouse run for every site. Avoid simultaneous local inference and heavyweight audit if memory pressure requires serialization. Record peak RSS/system memory, CPU/time, artifact bytes and failure. A 4 GB-class machine is a feasibility target, not guaranteed support. Provide explicit limited audit mode and optional cloud GPT with user-funded key; no automatic switch.

## 4. Scheduling

Manual execution required. Scheduled local discovery is a post-core reliability gate within initial product scope, continuous mode deferred. Schedule record: campaign revision, timezone (IANA), recurrence, enabled state, last/next due, missed-run policy and last outcome. Proposed default: one run at a time, skip overlapping invocation with visible reason, missed runs recorded and operator may choose one catch-up run. No duplicate occurrence (schedule ID + due timestamp). Host uptime required; do not automatically burst through all missed schedules. OS Task Scheduler vs in-app scheduler remains open pending startup/worker model. No actual recurring task is created by documentation.

## 5. Logs, maintenance and backups

Structured operational log plus durable run events. Provide local health view: worker heartbeat, queue state, DB availability, provider/source health, disk usage, last backup, recent errors. Redact credentials and minimize personal data. Rotate diagnostic logs; retain only approved duration. Do not log private model chain-of-thought.

Backups: consistent SQLite snapshot including committed WAL data via supported backup mechanism, artifact manifest/hash, nonsecret configuration and schema version; omit credential material. Avoid copying a live DB file alone. Restore to a separate directory first; verify migration compatibility, references/hashes and job recovery; require confirmation before replacing active data. Export is not a full backup. Document data directory and cleanup; never delete operator data on application upgrade without consent.

## 6. Acceptance and open decisions

Verify clean launch, missing prerequisites, occupied port, duplicate start, provider outage, host restart, browser disconnect, cancellation, SQLite lock, low disk/memory, backup/restore, schedule overlap/missed run and version compatibility. Explicitly measure local inference and browser audit together on representative hardware. No distribution installer or production availability claim yet. Exact Python/Node versions, installation mechanism, OS support matrix, log retention, artifact quotas, update channel, scheduler and minimum RAM remain to validate.

## 7. Discovery workspace and optional UI generation

Deterministic UI starts and browses stored records when provider, assistant or renderer unavailable. Feature-gate optional dependencies; pin compatible versions after feasibility and expose redacted diagnostics. Separate surface/session from worker lifecycle; reconnect durable events, discard stale surface, do not rerun research. Bound queries, paginate, lazy-load detail/artifacts and limit presentation calls on low-resource hosts. Measure bundle/runtime/RAM and latency before enabling by default. Include durable collections/preferences/chat in approved retention and backups only once implemented. No mandatory cloud or map service.

## TCT-024 remediation candidate (pending verification)

See [implementation and compatibility notes](../tests/features/evaluation/REMEDIATION.md) for the versioned evidence backup format, isolated restore, occurrence history, heartbeat, and scheduling rules. Confirmed active replacement is disabled until a verified coordination protocol exists. Do not treat a fresh heartbeat as a guarantee of future execution or a configured provider as reachable.
