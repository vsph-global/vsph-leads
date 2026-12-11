# TCT-024 remediation — implementation handoff (unverified candidate)

The original REPORT.md and labels remain historical evidence. Base application
82e3914b25cfe9ba5ceacffa1d5ae14d2dcb67ae; evaluation parent
5b8d3eec236733a68e0b085f24ba641c11ef940d. All new application results are NOT RUN
until owner-side verification. GitHub connector publication is not runtime proof.

| Defect | Candidate implementation | Remaining verification |
|---|---|---|
| EV-001 | Approved v1 weight schema, full weights and digest frozen at launch, actual weighted score, assessment/export provenance | A/B persisted scores, stale preview, restart, legacy export and review UI |
| EV-002 | SQLite backup API under shared writer lock, validated managed PNGs and versioned manifest, isolated restore | Real artifact hashes, evidence reads, failure/interrupt and Windows path tests |
| EV-003 | Scheduler and activation in one serialized transaction; stable occurrence ID and history | Concurrent dispatch, rollback/restart, failure and missed/overlap paths |
| EV-004 | IANA recurrence in local time, persisted UTC, tzdata dependency | Windows locked install, offset and DST tests |
| EV-005 | Database schema/FK checks; heartbeat, settings status and CSRF-protected operations UI | Worker process and stale/stop tests; provider and database state tests |
| EV-007 | Unsafe confirmed in-place replacement disabled; isolated validation supported | BLOCKED: cross-process maintenance and active replacement recovery protocol not complete |
| EV-006 | No independent labels added | BLOCKED: independent held-out evaluation |

## Compatibility and decisions

Only qualification weight rules are executable. Other knowledge kinds remain
stored definitions; existing recorded-only source, mapping and gate policy
remain unchanged. Manual launch binds the approved version ID from preview;
scheduled launch selects the approved version at dispatch. A missing approval
uses fixture rules; invalid or ambiguous approval fails closed. Legacy snapshots
are not rewritten. Old partial-weight rules must be superseded with a valid
version. Qualification rules are frozen in JSON, without a destructive migration.

Migration 0017_operations_tracking adds worker_heartbeats and schedule_occurrences
with unique (schedule_id, intended_at) and campaign run reference. Upgrade a
disposable copy first using init. No destructive downgrade. A pre-upgrade reviewed
backup is required for rollback. Old database-only backups are not accepted by
the new versioned validation flow; preserve them separately.

Schedules are manually invoked. UTC timestamps derive from IANA local time;
first DST fold only; nonexistent local times skipped. Skip drops an occurrence
if another occurrence is already due; catchup dispatches at most one stored
occurrence and advances to a future time. Globally active campaigns prevent
overlap. Existing invalid legacy due values are skipped and recalculated.
Schedule history includes sanitized outcomes and the activated campaign ID.

Worker heartbeat represents loop progress, not proof of PID liveness; fresh
heartbeat at most 60 seconds old. Long work may be reported stale conservatively.
A copied workspace clears worker heartbeats. Provider status never claims live
connectivity from configuration; no new network call is introduced.

Backup format v1 is a directory containing workspace.sqlite3, manifest.json and
workspace.sqlite3.browser-artifacts when required. Manifest holds backup ID,
timestamp, revision, byte size and SHA-256 for database and managed PNGs.
Copy committed artifact rows only; no cache, credential or arbitrary directory
traversal. Stage before publishing. Validate complete bundle before isolated
restoration. In-place confirmed restore is rejected even when the worker is
stopped; do not bypass. Stop server and worker before manually selecting a
validated separate workspace via --db. Keep original workspace and backup
untouched. Do not claim an atomic multi-file restore or complete EV-007.

## Verification

Run verify-remediation.ps1 in a clean dedicated worktree. It records exact HEAD,
ancestry, scoped diff, locked dependency installs, syntax, focused and complete
regressions, browser, B0/A1 replay, M0 checks and JUnit/JSON evidence. It has not
been executed on the candidate. The original 385 pass / 1 skip result is only
for the baseline. Do not infer after metrics, release acceptance, external
provider availability, real commercial accuracy or production readiness.

No PR created, no upstream merge, no TCT-025 work. Manual operator acceptance,
cross-process active restore, additional interruption/negative tests and
independent evaluation remain gates. Direct repository checkout was unavailable
in the authoring runtime; bootstrap and integration checks were not exhaustive.
