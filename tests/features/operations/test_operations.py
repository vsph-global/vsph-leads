"""TCT-022 local operations: backup/restore, schedules, health."""
import json
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import REVISION, engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.http_audit.service import AuditService
from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.durable_run.service import DurableRunService
from vsph_leads.contact_research.service import ContactService
from vsph_leads.operations.contracts import BackupResult, RestoreResult, Schedule, ScheduleCreate
from vsph_leads.operations.service import OperationsService
from vsph_leads.campaign_journey.service import CampaignService
from vsph_leads.campaign_journey.configuration import CampaignDraftRequest
from vsph_leads.qualification.service import QualificationService
from sqlalchemy import text

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[3] / 'tests/contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def seed_db(tmp_path):
    db = tmp_path / 'operations.sqlite3'
    initialize(db)
    engine = engine_for(db)
    service = DiscoveryService(engine)
    service.import_seed(Seed(**ASTER))
    engine.dispose()
    return db


def campaign_service(db):
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    durable = DurableRunService(engine, discovery, audit)
    qualification = QualificationService(engine, discovery, audit,
        BrowserAuditService(engine, audit, audit, db), durable,
        ContactService(engine, discovery))
    return CampaignService(engine, discovery, durable, qualification)


def make_draft(db):
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    durable = DurableRunService(engine, discovery, audit)
    qualification = QualificationService(engine, discovery, audit,
        BrowserAuditService(engine, audit, audit, db), durable,
        ContactService(engine, discovery))
    svc = CampaignService(engine, discovery, durable, qualification)
    draft = svc.store.create_draft(CampaignDraftRequest(
        name='test-campaign',
        skill={'schema_version': 1, 'skill_id': 'opportunity_finder', 'skill_version': 1,
               'inputs': {'query': 'campaign demo', 'city': 'Sample North', 'candidate_limit': 4}},
        opportunity_target=1,
    ))
    engine.dispose()
    return draft


def test_revision_and_migration(tmp_path):
    db = tmp_path / 'operations-migration.sqlite3'
    initialize(db)
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT version_num FROM alembic_version').fetchone() == (REVISION,)
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='campaign_schedules'"
        ).fetchone() is not None


def test_backup_and_restore_round_trip(tmp_path):
    db = seed_db(tmp_path)
    draft = make_draft(db)
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    svc = OperationsService(engine, discovery)
    backup_dir = tmp_path / 'backups'
    backup_dir.mkdir()
    result = svc.backup(backup_dir)
    assert isinstance(result, BackupResult)
    assert result.schema_version == REVISION
    assert result.size_bytes > 0
    assert os.path.exists(result.database_path)
    # Backup file is a valid SQLite with same data
    with sqlite3.connect(result.database_path) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
        assert conn.execute('SELECT version_num FROM alembic_version').fetchone() == (REVISION,)
        count = conn.execute('SELECT COUNT(*) FROM companies').fetchone()[0]
        assert count == 1
    # Restore validates but does not replace without confirm
    restored = svc.restore(result.database_path, confirm=False)
    assert isinstance(restored, RestoreResult)
    assert restored.validated
    # Active DB untouched
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM campaign_schedules').fetchone()[0] == 0


def test_schedule_crud(tmp_path):
    db = seed_db(tmp_path)
    draft = make_draft(db)
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    svc = OperationsService(engine, discovery)
    created = svc.create_schedule(ScheduleCreate(
        campaign_id=draft.id,
        campaign_revision=draft.revision,
        timezone='UTC',
        recurrence='daily 02:00',
    ))
    assert created.id
    assert created.status == 'enabled'
    assert created.next_due is not None
    schedules = svc.list_schedules()
    assert len(schedules) == 1
    assert schedules[0].id == created.id
    # Disable
    disabled = svc.disable_schedule(created.id)
    assert disabled.status == 'disabled'
    # Enable
    enabled = svc.enable_schedule(created.id)
    assert enabled.status == 'enabled'


def test_health_endpoint(tmp_path):
    db = seed_db(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        r = client.get('/api/operations/health', headers=headers(client))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body['status'] in ('ok', 'warn', 'fail')
        assert len(body['checks']) > 0
        checks = {c['name']: c for c in body['checks']}
        assert checks['database']['status'] == 'ok'
        assert checks['worker']['status'] == 'warn'
        assert 'unverified' in checks['worker']['detail']
        assert checks['provider']['status'] == 'warn'
        assert checks['provider']['detail'] == 'no provider configured'


def test_run_schedules_due(tmp_path):
    db = seed_db(tmp_path)
    draft = make_draft(db)
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    svc = OperationsService(engine, discovery)
    # Create a schedule due in the past
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    created = svc.create_schedule(ScheduleCreate(
        campaign_id=draft.id,
        campaign_revision=draft.revision,
        timezone='UTC',
        recurrence='daily 02:00',
    ))
    # Manually set next_due to past to simulate due
    engine = engine_for(db)
    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE campaign_schedules SET next_due=:nd, last_due=NULL WHERE id=:id
        """), {'nd': past.isoformat(), 'id': created.id})
    engine.dispose()
    processed = svc.run_due_schedules()
    assert processed == 1
    updated = svc.get_schedule(created.id)
    assert updated.last_due is not None
    assert updated.next_due is not None
    assert updated.next_due > updated.last_due

def test_health_cli_uses_real_dependencies(tmp_path, capsys):
    from vsph_leads.cli import main
    db = seed_db(tmp_path)
    assert main(['--db', str(db), 'operations', 'health']) == 0
    checks = {c['name']: c for c in json.loads(capsys.readouterr().out)['checks']}
    assert checks['database']['status'] == 'ok'
    assert checks['worker']['status'] == 'warn'
    assert checks['provider']['detail'] == 'no provider configured'


def test_database_health_schema_mismatch(tmp_path):
    db = seed_db(tmp_path)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE alembic_version SET version_num='unexpected'")
    engine = engine_for(db)
    try:
        svc = OperationsService(engine, DiscoveryService(engine))
        check = svc._check_database()
        assert check.status == 'fail'
        assert check.detail == 'unsupported database schema revision'
    finally:
        engine.dispose()


def test_database_health_missing_does_not_create_database(tmp_path):
    db = tmp_path / 'absent.sqlite3'
    engine = engine_for(db)
    try:
        svc = OperationsService(engine, DiscoveryService(engine), data_dir=tmp_path)
        check = svc._check_database()
        assert check.status == 'fail'
        assert not db.exists()
    finally:
        engine.dispose()
