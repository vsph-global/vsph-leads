"""Local operations: backup/restore, schedules, health.

Read-only by default; backup/restore and schedule execution mutate only under
explicit confirmation. No OS task scheduler is created by this ticket --
`run_due_schedules()` is invoked manually via the CLI (or wired by the operator
to the OS scheduler), consistent with the manual-execution default in
13_OPERATIONS.md.
"""
import hashlib
import json
import os
import re
import stat
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from ..browser_audit.artifacts import Artifacts, MAX_STORAGE, regular
from ..browser_audit.contracts import CaptureRead
from ..campaign_journey.service import CampaignService
from ..discovery.service import DiscoveryService
from ..durable_run.heartbeat import STALE_SECONDS
from ..provider_settings.service import SettingsService
from .contracts import (BackupResult, HealthComponent, HealthView, RestoreResult,
                        Schedule, ScheduleCreate, ScheduleOccurrence)

try:  # current revision lives in db.py
    from ..db import REVISION
except Exception:  # pragma: no cover - fallback for standalone tests
    REVISION = '0017_operations_tracking'  # type: ignore[assignment]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _parse_next_due(recurrence: str, after: datetime, timezone_name: str = 'UTC') -> datetime:
    """Next daily local occurrence in UTC; skip nonexistent times, use first fold."""
    match = re.fullmatch(r'daily ([0-9]{2}):([0-9]{2})', recurrence.strip())
    if not match:
        raise ValueError('Unsupported daily recurrence')
    hour, minute = map(int, match.groups())
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError('Unsupported recurrence time')
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ValueError('Invalid or unavailable IANA timezone') from None
    if after.tzinfo is None or after.utcoffset() is None:
        raise ValueError('Recurrence requires a timezone-aware reference')
    after = after.astimezone(timezone.utc)
    day = after.astimezone(zone).date()
    for offset in range(370):
        local = datetime.combine(day + timedelta(days=offset), datetime.min.time()).replace(
            hour=hour, minute=minute, tzinfo=zone, fold=0)
        candidate = local.astimezone(timezone.utc)
        if candidate.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
            continue  # spring-forward gap, or a skipped local date
        if candidate > after:
            return candidate
    raise ValueError('No supported occurrence in recurrence window')


class OperationsService:
    def __init__(self, engine: Engine, discovery: DiscoveryService,
                 campaign_service: CampaignService | None = None,
                 data_dir: str | Path | None = None,
                 *, settings: SettingsService | None = None):
        self.engine = engine
        self.discovery = discovery
        self.campaign_service = campaign_service
        self.settings = settings
        self.data_dir = Path(data_dir) if data_dir else Path.home() / '.vsph-leads'
        self.data_dir.mkdir(parents=True, exist_ok=True)

    # -- backup / restore -------------------------------------------------
    def backup(self, backup_dir: str | Path) -> BackupResult:
        active = Path(self.engine.url.database).resolve()
        managed = Artifacts(active)
        backup_dir = Path(backup_dir).resolve()
        if backup_dir == managed.root or managed.root in backup_dir.parents:
            raise ValueError('Backup destination cannot be inside managed artifact storage')
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_id = str(uuid4())
        captured_at = _now()
        final = backup_dir / backup_id
        stage = Path(tempfile.mkdtemp(prefix='.incomplete-', dir=backup_dir))
        dest = stage / 'workspace.sqlite3'
        try:
            # Browser file creation/reconciliation uses this same SQLite writer
            # lock. A separate read connection can snapshot committed WAL data.
            with self.engine.connect() as lock:
                lock.exec_driver_sql('BEGIN IMMEDIATE')
                with closing(sqlite3.connect(active.as_uri() + '?mode=ro', uri=True)) as source, \
                     closing(sqlite3.connect(dest)) as target:
                    source.backup(target)
                    target.execute('PRAGMA journal_mode=DELETE').fetchone()
                schema, manifest = self._copy_snapshot_artifacts(dest, managed, Artifacts(dest))
                lock.commit()
            digest = self._file_hash(dest)
            size = dest.stat().st_size
            metadata = dict(format_version=1, backup_id=backup_id,
                            captured_at=_iso(captured_at), schema_version=schema,
                            database_hash=digest, size_bytes=size,
                            database='workspace.sqlite3', artifact_manifest=manifest)
            with (stage / 'manifest.json').open('x', encoding='utf-8') as f:
                json.dump(metadata, f, sort_keys=True, indent=2)
                f.flush()
                os.fsync(f.fileno())
            self._validate_bundle(dest)
            stage.rename(final)
        except BaseException:
            # Never publish an incomplete backup as a valid bundle.
            shutil.rmtree(stage, ignore_errors=True)
            raise
        return BackupResult(
            backup_id=backup_id, database_path=str(final / dest.name),
            database_hash=digest, artifact_manifest=manifest, schema_version=schema,
            captured_at=captured_at, size_bytes=size)

    def _copy_snapshot_artifacts(self, db: Path, source: Artifacts,
                                 destination: Artifacts | None = None):
        self._safe_file(db)
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro&immutable=1', uri=True)) as conn:
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Backup database integrity check failed')
            if conn.execute('PRAGMA foreign_key_check').fetchone() is not None:
                raise ValueError('Backup foreign-key check failed')
            schema = conn.execute('SELECT version_num FROM alembic_version').fetchall()
            if schema != [(REVISION,)]:
                raise ValueError('Backup database schema incompatible')
            rows = conn.execute("""
                SELECT id,audit_id,company_id,capture_json FROM browser_artifacts ORDER BY id
                LIMIT 10001
            """).fetchall()
        if len(rows) > 10000:
            raise ValueError('Backup artifact count exceeds supported bound')
        manifest = []
        total = 0
        if destination is not None and rows:
            destination.directory(True)
        for artifact_id, audit_id, company_id, raw in rows:
            capture = CaptureRead.model_validate_json(raw)
            meta = capture.artifact
            if (meta.id, meta.audit_id, meta.company_id) != (artifact_id, audit_id, company_id):
                raise ValueError('Backup artifact ownership mismatch')
            if any((o.artifact_id, o.audit_id, o.company_id) !=
                   (artifact_id, audit_id, company_id) for o in capture.observations):
                raise ValueError('Backup evidence reference mismatch')
            total += meta.byte_size
            if total > MAX_STORAGE:
                raise ValueError('Backup artifact quota exceeded')
            data = source.read(meta)
            if destination is not None:
                destination.write(meta, data)
            path = (destination or source).path(meta.id)
            manifest.append(dict(path=path.relative_to(db.parent).as_posix(),
                                 size=meta.byte_size, hash=meta.sha256))
        return REVISION, manifest

    @staticmethod
    def _safe_file(path: Path) -> None:
        info = path.lstat()
        if not regular(info) or path.resolve() != path:
            raise ValueError('Unsafe backup file')

    def _validate_bundle(self, db: Path):
        self._safe_file(db)
        folder = db.parent
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or folder.resolve() != folder or (
            getattr(info, 'st_file_attributes', 0) &
            getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
        ):
            raise ValueError('Unsafe backup directory')
        sidecar = folder / 'manifest.json'
        self._safe_file(sidecar)
        if sidecar.stat().st_size > 4 * 1024 * 1024:
            raise ValueError('Backup manifest too large')
        try:
            metadata = json.loads(sidecar.read_text(encoding='utf-8'))
        except (UnicodeError, json.JSONDecodeError):
            raise ValueError('Invalid backup manifest') from None
        required = {'format_version', 'backup_id', 'captured_at', 'schema_version',
                    'database_hash', 'size_bytes', 'database', 'artifact_manifest'}
        if (not isinstance(metadata, dict) or set(metadata) != required
                or type(metadata['format_version']) is not int or metadata['format_version'] != 1
                or metadata['database'] != db.name or db.name != 'workspace.sqlite3'
                or metadata['schema_version'] != REVISION):
            raise ValueError('Unsupported backup format')
        if metadata['size_bytes'] != db.stat().st_size or metadata['database_hash'] != self._file_hash(db):
            raise ValueError('Backup database digest mismatch')
        store = Artifacts(db)
        schema, manifest = self._copy_snapshot_artifacts(db, store)
        if manifest != metadata['artifact_manifest']:
            raise ValueError('Backup artifact manifest mismatch')
        expected = {db.name, sidecar.name}
        if manifest:
            expected.add(store.root.name)
            store.directory()
            if {p.name for p in store.root.iterdir()} != {Path(m['path']).name for m in manifest}:
                raise ValueError('Unexpected or missing backup artifact')
        if {p.name for p in folder.iterdir()} != expected:
            raise ValueError('Unexpected backup contents')
        return metadata

    def restore(self, path: str | Path, confirm: bool = False) -> RestoreResult:
        # No process-wide maintenance protocol exists yet. Do not replace
        # the active database or artifacts from a running application.
        if confirm:
            raise ValueError('Active restore unavailable pending workspace coordination; validate into an isolated workspace instead')
        backup_path = Path(os.path.abspath(path))
        if not backup_path.is_file():
            raise FileNotFoundError('Backup database not found')
        metadata = self._validate_bundle(backup_path)
        restore_dir = Path(tempfile.mkdtemp(prefix='vsph-restore-')).resolve()
        restored = restore_dir / backup_path.name
        try:
            shutil.copyfile(backup_path, restored)
            if self._file_hash(restored) != metadata['database_hash']:
                raise ValueError('Backup changed during staging')
            _, manifest = self._copy_snapshot_artifacts(
                restored, Artifacts(backup_path), Artifacts(restored))
            if manifest != metadata['artifact_manifest']:
                raise ValueError('Backup artifacts changed during staging')
            recovered_jobs = self._recover_stale_leases(str(restored))
            self._copy_snapshot_artifacts(restored, Artifacts(restored))
        except BaseException:
            shutil.rmtree(restore_dir, ignore_errors=True)
            raise
        return RestoreResult(
            restored_from=str(backup_path), restored_to=str(restored),
            database_hash=self._file_hash(restored), schema_version=REVISION,
            validated=True, recovered_jobs=recovered_jobs, restored_at=_now())

    def _recover_stale_leases(self, db_path: str) -> int:
        with closing(sqlite3.connect(db_path)) as conn:
            conn.execute('BEGIN IMMEDIATE')
            now = _iso(_now())
            conn.execute('DELETE FROM worker_heartbeats')  # restored workers do not exist here
            cur = conn.execute("""
                UPDATE jobs SET state='recoverable', lease_owner=NULL,
                    lease_expires_at=NULL, updated_at=?
                WHERE state='running' AND (
                    lease_expires_at IS NULL OR lease_expires_at < ?)
            """, (now, now))
            conn.commit()
            return cur.rowcount

    # -- schedules ----------------------------------------------------------
    def create_schedule(self, request: ScheduleCreate) -> Schedule:
        self._validate_campaign(request.campaign_id, request.campaign_revision)
        schedule_id = str(uuid5(NAMESPACE_URL,
                                f'vsph:schedule:v1:{request.campaign_id}:{uuid4()}'))
        now = _now()
        next_due = _parse_next_due(request.recurrence, now, request.timezone)
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO campaign_schedules
                (id, campaign_id, campaign_revision, timezone, recurrence,
                 status, last_due, next_due, missed_policy, last_outcome, created_at, updated_at)
                VALUES (:id, :campaign_id, :campaign_revision, :timezone, :recurrence,
                        'enabled', NULL, :next_due, :missed_policy, NULL, :created_at, :created_at)
            """), dict(id=schedule_id, campaign_id=request.campaign_id,
                       campaign_revision=request.campaign_revision,
                       timezone=request.timezone, recurrence=request.recurrence,
                       next_due=_iso(next_due), missed_policy=request.missed_policy,
                       created_at=_iso(now)))
        return Schedule(id=schedule_id, campaign_id=request.campaign_id,
                        campaign_revision=request.campaign_revision,
                        timezone=request.timezone, recurrence=request.recurrence,
                        status='enabled', last_due=None, next_due=next_due,
                        missed_policy=request.missed_policy,
                        last_outcome=None, created_at=now)

    def list_schedules(self) -> list[Schedule]:
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            rows = conn.execute(text("""
                SELECT id, campaign_id, campaign_revision, timezone, recurrence,
                       status, last_due, next_due, missed_policy, last_outcome, created_at
                FROM campaign_schedules ORDER BY created_at DESC, id
            """)).mappings().all()
            conn.commit()
        return [self._schedule_from_row(r) for r in rows]

    def get_schedule(self, schedule_id: str) -> Schedule | None:
        with self.engine.connect() as conn:
            row = conn.execute(text("""
                SELECT id, campaign_id, campaign_revision, timezone, recurrence,
                       status, last_due, next_due, missed_policy, last_outcome, created_at
                FROM campaign_schedules WHERE id=:id
            """), {'id': schedule_id}).mappings().one_or_none()
            conn.commit()
        return None if row is None else self._schedule_from_row(row)

    def _schedule_from_row(self, row) -> Schedule:
        return Schedule(
            id=row.id, campaign_id=row.campaign_id,
            campaign_revision=row.campaign_revision, timezone=row.timezone,
            recurrence=row.recurrence, status=row.status,
            last_due=datetime.fromisoformat(row.last_due) if row.last_due else None,
            next_due=datetime.fromisoformat(row.next_due) if row.next_due else None,
            missed_policy=row.missed_policy,
            last_outcome=row.last_outcome,
            created_at=datetime.fromisoformat(row.created_at),
        )

    def enable_schedule(self, schedule_id: str) -> Schedule:
        return self._set_status(schedule_id, 'enabled')

    def disable_schedule(self, schedule_id: str) -> Schedule:
        return self._set_status(schedule_id, 'disabled')

    def _set_status(self, schedule_id: str, status: str) -> Schedule:
        with self.engine.begin() as conn:
            row = conn.execute(text("""
                UPDATE campaign_schedules SET status=:status WHERE id=:id
                RETURNING id, campaign_id, campaign_revision, timezone, recurrence,
                          status, last_due, next_due, missed_policy, last_outcome,
                          created_at
            """), {'id': schedule_id, 'status': status}).mappings().one_or_none()
            conn.commit()
        if row is None:
            raise LookupError('Schedule not found')
        return self._schedule_from_row(row)

    def run_due_schedules(self) -> int:
        """Atomically launch and advance each due occurrence in the workspace DB."""
        from ..campaign_journey.store import QueueRequest

        now = _now()
        processed = 0
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            due = conn.execute(text("""
                SELECT id, campaign_id, campaign_revision, next_due, recurrence,
                       timezone, missed_policy
                FROM campaign_schedules
                WHERE status='enabled' AND next_due IS NOT NULL AND next_due <= :now
                ORDER BY next_due ASC, id
            """), {'now': _iso(now)}).mappings().all()
            for row in due:
                intended = datetime.fromisoformat(row['next_due'])
                key = str(uuid5(NAMESPACE_URL, f"vsph:schedule-occurrence:v1:{row['id']}:{_iso(intended)}"))
                run_id = None
                reason = 'campaign_service_unavailable'
                try:
                    next_due = _parse_next_due(row['recurrence'], now, row['timezone'])
                    expected = _parse_next_due(row['recurrence'],
                        intended - timedelta(microseconds=1), row['timezone'])
                except ValueError:
                    conn.execute(text("""
                        UPDATE campaign_schedules SET status='disabled',
                          last_outcome='failed_invalid_recurrence', updated_at=:now
                        WHERE id=:id
                    """), {'id': row['id'], 'now': _iso(now)})
                    self._record_occurrence(conn, key, row['id'], intended, now,
                                            'failed', 'invalid_recurrence', None, None)
                    processed += 1
                    continue
                outcome = 'failed'
                # Existing pre-fix non-UTC due times may be wrong. Never dispatch
                # a stored occurrence that does not match its local recurrence.
                if intended != expected:
                    outcome, reason = 'skipped_invalid_legacy_due', 'invalid_legacy_due'
                elif (row['missed_policy'] == 'skip' and
                      _parse_next_due(row['recurrence'], intended, row['timezone']) <= now):
                    outcome, reason = 'skipped_missed', 'missed_policy_skip'
                elif conn.execute(text("""
                    SELECT 1 FROM campaign_runs r JOIN campaign_activations a
                    ON a.campaign_run_id=r.id
                    WHERE r.status IN ('queued','running','cancelling','recoverable') LIMIT 1
                """)).scalar_one_or_none():
                    outcome, reason = 'skipped_overlap', 'active_campaign'
                elif self.campaign_service is not None:
                    try:
                        # Roll back both queue and activation on failure; the
                        # outer commit records launch and occurrence together.
                        with conn.begin_nested():
                            run = self.campaign_service.launch_in_transaction(
                                conn, row['campaign_id'], QueueRequest(
                                    request_id=key, draft_revision=row['campaign_revision'],
                                    confirmed=True), scheduled=True)
                        run_id = run.id
                        outcome, reason = 'launched', 'campaign_activated'
                    except (ValueError, LookupError):
                        outcome, reason = 'failed', 'campaign_configuration_rejected'
                conn.execute(text("""
                    UPDATE campaign_schedules SET last_due=:due, next_due=:next_due,
                        last_outcome=:outcome, updated_at=:now WHERE id=:id
                """), dict(id=row['id'], due=_iso(intended), now=_iso(now),
                           next_due=_iso(next_due), outcome=outcome))
                self._record_occurrence(conn, key, row['id'], intended, now, outcome, reason,
                                        run_id, next_due)
                processed += 1
            conn.commit()
        return processed

    def _record_occurrence(self, conn, key, schedule_id, intended, now, outcome, reason, run_id, next_due):
        conn.execute(text('''INSERT INTO schedule_occurrences
            (id,schedule_id,intended_at,processed_at,outcome,reason,campaign_run_id,next_due)
            VALUES (:id,:schedule,:intended,:now,:outcome,:reason,:run,:next_due)'''),
            dict(id=key, schedule=schedule_id, intended=_iso(intended), now=_iso(now),
                 outcome=outcome, reason=reason, run=run_id, next_due=_iso(next_due) if next_due else None))

    def schedule_history(self, schedule_id: str, limit: int = 50) -> list[ScheduleOccurrence]:
        if not 1 <= limit <= 100:
            raise ValueError('Invalid history limit')
        with self.engine.connect() as conn:
            rows = conn.execute(text('''SELECT * FROM schedule_occurrences WHERE schedule_id=:id
                ORDER BY intended_at DESC LIMIT :limit'''), dict(id=schedule_id, limit=limit)).mappings().all()
        return [ScheduleOccurrence.model_validate(dict(row)) for row in rows]

    # -- health -------------------------------------------------------------
    def health(self) -> HealthView:
        checks: list[HealthComponent] = []
        checks.append(self._check_database())
        checks.append(self._check_worker())
        checks.append(self._check_provider())
        overall = 'fail' if any(c.status == 'fail' for c in checks) else \
            ('warn' if any(c.status == 'warn' for c in checks) else 'ok')
        return HealthView(status=overall, checks=checks, checked_at=_now())

    def _check_database(self) -> HealthComponent:
        def report(status, detail):
            return HealthComponent(name='database', status=status, detail=detail)

        database = self.engine.url.database
        if database and database != ':memory:' and not Path(database).is_file():
            return report('fail', 'workspace database missing or inaccessible')
        try:
            with self.engine.connect() as conn:
                conn.exec_driver_sql('BEGIN')
                conn.execute(text('SELECT 1')).scalar_one()
                tables = set(conn.execute(text(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )).scalars())
                if 'alembic_version' not in tables:
                    return report('fail', 'database schema uninitialized')
                revisions = conn.execute(text('SELECT version_num FROM alembic_version')).scalars().all()
                if not revisions:
                    return report('fail', 'database schema uninitialized')
                if revisions != [REVISION]:
                    return report('fail', 'unsupported database schema revision')
                if not {'jobs', 'campaign_schedules', 'companies', 'worker_heartbeats', 'schedule_occurrences'} <= tables:
                    return report('fail', 'required database tables missing')
                fk = conn.exec_driver_sql('PRAGMA foreign_key_check').fetchmany(1)
                if fk:
                    return report('fail', 'database foreign-key integrity violation')
                conn.commit()
            return report('ok', f'schema={REVISION}, foreign_keys=clean')
        except OperationalError as exc:
            code = getattr(exc.orig, 'sqlite_errorcode', None)
            if isinstance(code, int) and (code & 255) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                return report('fail', 'database temporarily unavailable (locked)')
            return report('fail', 'database operation failed or database inaccessible')
        except SQLAlchemyError:
            return report('fail', 'database health-check execution failed')
        except Exception:
            return report('fail', 'internal database health-check failure')

    def _check_worker(self) -> HealthComponent:
        try:
            now = _now()
            with self.engine.connect() as conn:
                stale = conn.execute(text("""
                    SELECT COUNT(*) FROM jobs WHERE state='running' AND
                    (lease_expires_at IS NULL OR lease_expires_at < :now)
                """), {'now': _iso(now)}).scalar_one()
                rows = conn.execute(text("SELECT state,heartbeat_at FROM worker_heartbeats")).all()
            fresh = [r for r in rows if r.state != 'stopped' and
                     0 <= (now - datetime.fromisoformat(r.heartbeat_at)).total_seconds() <= STALE_SECONDS]
            if stale:
                return HealthComponent(name='worker', status='warn', detail=f'{stale} stale lease(s)')
            if fresh:
                state = 'working' if any(r.state == 'working' for r in fresh) else 'idle'
                return HealthComponent(name='worker', status='ok', detail=f'recent worker-loop heartbeat; {state}')
            if rows and all(r.state == 'stopped' for r in rows):
                detail = 'workers stopped'
            elif rows:
                detail = 'worker heartbeat stale; readiness unverified'
            else:
                detail = 'no worker heartbeat; readiness unverified'
            return HealthComponent(name='worker', status='warn', detail=detail)
        except Exception:
            return HealthComponent(name='worker', status='fail', detail='worker heartbeat check failed')

    def _check_provider(self) -> HealthComponent:
        if self.settings is None:
            return HealthComponent(name='provider', status='warn',
                                   detail='provider settings dependency unavailable')
        try:
            settings = self.settings.status()
        except Exception:
            return HealthComponent(name='provider', status='warn',
                                   detail='provider settings unreadable or invalid')
        state = settings.configuration_state
        if state == 'unconfigured':
            detail = 'no provider configured'
        elif state == 'credential_unavailable':
            detail = 'provider credential missing or unavailable'
        elif state == 'configured':
            if settings.model_available is True:
                detail = 'provider configured; model previously listed; live connectivity unverified'
            elif settings.model_available is False:
                detail = 'provider configured; selected model absent from last discovery'
            else:
                detail = 'provider configured; model availability unverified'
        else:
            detail = 'provider configuration state unknown'
        return HealthComponent(name='provider', status='warn', detail=detail)

    # -- helpers ------------------------------------------------------------
    def _validate_campaign(self, campaign_id: str, revision: int) -> None:
        from ..campaign_journey.store import _read_draft
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            draft = _read_draft(conn, campaign_id)
            conn.commit()
        if draft.revision != revision:
            raise ValueError(
                f'Campaign {campaign_id} revision {draft.revision} != scheduled {revision}')

    def _file_hash(self, path: Path) -> str:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
        return h.hexdigest()
