"""Local operations: backup/restore, schedules, health.

Read-only by default; backup/restore and schedule execution mutate only under
explicit confirmation. No OS task scheduler is created by this ticket --
`run_due_schedules()` is invoked manually via the CLI (or wired by the operator
to the OS scheduler), consistent with the manual-execution default in
13_OPERATIONS.md.
"""
import hashlib
import shutil
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from ..campaign_journey.service import CampaignService
from ..discovery.service import DiscoveryService
from ..provider_settings.service import SettingsService
from .contracts import (BackupResult, HealthComponent, HealthView, RestoreResult,
                        Schedule, ScheduleCreate)

try:  # current revision lives in db.py
    from ..db import REVISION
except Exception:  # pragma: no cover - fallback for standalone tests
    REVISION = '0016_operations'  # type: ignore[assignment]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _parse_next_due(recurrence: str, after: datetime) -> datetime:
    """Parse a simple 'daily HH:MM' recurrence into the next due time after `after`."""
    parts = recurrence.strip().split()
    if len(parts) != 2 or parts[0] != 'daily':
        raise ValueError(f'Unsupported recurrence: {recurrence}')
    hh_mm = parts[1].split(':')
    if len(hh_mm) != 2:
        raise ValueError(f'Unsupported recurrence time: {parts[1]}')
    hour, minute = int(hh_mm[0]), int(hh_mm[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f'Unsupported recurrence time: {parts[1]}')
    candidate = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= after:
        candidate += timedelta(days=1)
    return candidate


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
        backup_dir = Path(backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_id = str(uuid5(NAMESPACE_URL, f'vsph:backup:v1:{_iso(_now())}'))
        dest = backup_dir / f'{backup_id}.sqlite3'
        # Consistent snapshot: checkpoint WAL then file-copy the live DB.
        with self.engine.connect() as conn:
            conn.exec_driver_sql('PRAGMA wal_checkpoint(TRUNCATE)')
            source = conn.connection
            dest_conn = sqlite3.connect(str(dest))
            try:
                source.backup(dest_conn)
            finally:
                dest_conn.close()
        size = dest.stat().st_size
        digest = self._file_hash(dest)
        schema_version = self._schema_version(dest)
        manifest = self._artifact_manifest()
        return BackupResult(
            backup_id=backup_id, database_path=str(dest),
            database_hash=digest, artifact_manifest=manifest,
            schema_version=schema_version, captured_at=_now(),
            size_bytes=size,
        )

    def restore(self, path: str | Path, confirm: bool = False) -> RestoreResult:
        backup_path = Path(path)
        if not backup_path.exists():
            raise FileNotFoundError(f'Backup not found: {path}')
        # Validate the backup file is a consistent SQLite at the current revision.
        with sqlite3.connect(str(backup_path)) as conn:
            integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
            if integrity != 'ok':
                raise ValueError(f'Backup integrity check failed: {integrity}')
            fk = conn.execute('PRAGMA foreign_key_check').fetchall()
            if fk:
                raise ValueError(f'Backup foreign-key check failed: {fk}')
            schema_version = conn.execute('SELECT version_num FROM alembic_version').fetchone()[0]
            if schema_version != REVISION:
                raise ValueError(
                    f'Backup schema {schema_version} does not match current {REVISION}')
        # Copy to a temporary restore location and recover stale leases there.
        restore_dir = Path(tempfile.mkdtemp(prefix='vsph-restore-'))
        restored = restore_dir / backup_path.name
        shutil.copy2(str(backup_path), str(restored))
        recovered_jobs = self._recover_stale_leases(str(restored))
        result = RestoreResult(
            restored_from=str(backup_path), restored_to=str(restored),
            database_hash=self._file_hash(restored), schema_version=schema_version,
            validated=True, recovered_jobs=recovered_jobs, restored_at=_now(),
        )
        if confirm:
            self._replace_active_db(restored)
        return result

    def _recover_stale_leases(self, db_path: str) -> int:
        with sqlite3.connect(db_path) as conn:
            conn.execute('BEGIN IMMEDIATE')
            now = _iso(_now())
            cur = conn.execute("""
                UPDATE jobs SET state='recoverable', lease_owner=NULL,
                    lease_expires_at=NULL, updated_at=?
                WHERE state='running' AND (
                    lease_expires_at IS NULL OR lease_expires_at < ?)
            """, (now, now))
            conn.commit()
            return cur.rowcount

    def _replace_active_db(self, restored: Path) -> None:
        self.engine.dispose()
        active = Path(self.engine.url.database)
        shutil.copy2(str(restored), str(active))
        self.engine = self._recreate_engine()
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            now = _iso(_now())
            conn.execute(text("""
                UPDATE jobs SET state='recoverable', lease_owner=NULL,
                    lease_expires_at=NULL, updated_at=:now
                WHERE state='running' AND (
                    lease_expires_at IS NULL OR lease_expires_at < :now)
            """), {'now': now})
            conn.commit()

    def _recreate_engine(self) -> Engine:
        from sqlalchemy import create_engine
        from sqlalchemy import event
        url = self.engine.url
        engine = create_engine(url, connect_args={'timeout': 5})

        @event.listens_for(engine, 'connect')
        def configure(connection, _record):
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('PRAGMA busy_timeout=5000')

        return engine

    # -- schedules ----------------------------------------------------------
    def create_schedule(self, request: ScheduleCreate) -> Schedule:
        self._validate_campaign(request.campaign_id, request.campaign_revision)
        schedule_id = str(uuid5(NAMESPACE_URL,
                                f'vsph:schedule:v1:{request.campaign_id}:{_iso(_now())}'))
        now = _now()
        next_due = _parse_next_due(request.recurrence, now)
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
        """Check due schedules and launch one campaign at a time.

        Returns the number of schedules processed. Does not create an automatic
        recurring scheduler -- invoke via CLI or wire to the OS scheduler externally.
        """
        now = _now()
        processed = 0
        with self.engine.begin() as conn:
            due = conn.execute(text("""
                SELECT id, campaign_id, campaign_revision FROM campaign_schedules
                WHERE status='enabled' AND next_due IS NOT NULL
                  AND next_due <= :now
                ORDER BY next_due ASC, id
            """), {'now': _iso(now)}).mappings().all()
            for row in due:
                schedule_id = row['id']
                campaign_id = row['campaign_id']
                revision = row['campaign_revision']
                outcome = 'skipped'
                try:
                    self._validate_campaign(campaign_id, revision)
                    if self.campaign_service is not None:
                        from ..campaign_journey.store import QueueRequest
                        self.campaign_service.launch(campaign_id, QueueRequest(
                            request_id=str(uuid4()),
                            draft_revision=revision,
                            confirmed=True,
                        ))
                    outcome = 'launched'
                except Exception:
                    outcome = 'failed'
                next_due = _parse_next_due(self._get_recurrence(schedule_id, conn), now)
                conn.execute(text("""
                    UPDATE campaign_schedules
                    SET last_due=:now, next_due=:next_due, last_outcome=:outcome,
                        updated_at=:now WHERE id=:id
                """), dict(id=schedule_id, now=_iso(now),
                           next_due=_iso(next_due), outcome=outcome))
                processed += 1
            conn.commit()
        return processed

    def _get_recurrence(self, schedule_id: str, conn) -> str:
        row = conn.execute(text("""
            SELECT recurrence FROM campaign_schedules WHERE id=:id
        """), {'id': schedule_id}).scalar_one()
        return row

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
                if not {'jobs', 'campaign_schedules', 'companies'} <= tables:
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
        # Lease state is not a process heartbeat. Until a durable worker
        # lifecycle contract exists, readiness must remain unverified.
        try:
            with self.engine.connect() as conn:
                stale = conn.execute(text("""
                    SELECT COUNT(*) FROM jobs
                    WHERE state='running' AND (
                        lease_expires_at IS NULL OR lease_expires_at < :now)
                """), {'now': _iso(_now())}).scalar_one()
            detail = ('worker readiness unverified; '
                      + (f'{stale} stale lease(s)' if stale else 'no stale leases'))
            return HealthComponent(name='worker', status='warn', detail=detail)
        except Exception:
            return HealthComponent(name='worker', status='fail',
                                   detail='worker lease check failed')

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

    def _schema_version(self, path: Path) -> str:
        with sqlite3.connect(str(path)) as conn:
            return conn.execute('SELECT version_num FROM alembic_version').fetchone()[0]

    def _artifact_manifest(self) -> list[dict[str, Any]]:
        manifest: list[dict[str, Any]] = []
        artifacts_dir = self.data_dir / 'artifacts'
        if artifacts_dir.is_dir():
            for p in sorted(artifacts_dir.rglob('*')):
                if p.is_file():
                    manifest.append({
                        'path': str(p.relative_to(self.data_dir)),
                        'size': p.stat().st_size,
                        'hash': self._file_hash(p),
                    })
        return manifest
