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
        BrowserAuditService(engine, discovery, audit, db), durable,
        ContactService(engine, discovery))
    return CampaignService(engine, discovery, durable, qualification)


def make_draft(db):
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    durable = DurableRunService(engine, discovery, audit)
    qualification = QualificationService(engine, discovery, audit,
        BrowserAuditService(engine, discovery, audit, db), durable,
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
    assert updated.last_outcome != 'launched'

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
        svc = OperationsService(engine, None, data_dir=tmp_path)  # no discovery initialization on absent DB
        check = svc._check_database()
        assert check.status == 'fail'
        assert not db.exists()
    finally:
        engine.dispose()

@pytest.mark.parametrize(('zone', 'recurrence', 'after', 'expected'), [
    ('Asia/Kolkata', 'daily 09:00', '2026-12-11T00:00:00+00:00', '2026-12-11T03:30:00+00:00'),
    ('America/New_York', 'daily 09:00', '2026-12-11T00:00:00+00:00', '2026-12-11T14:00:00+00:00'),
    ('Asia/Kathmandu', 'daily 09:00', '2026-12-11T00:00:00+00:00', '2026-12-11T03:15:00+00:00'),
    ('America/New_York', 'daily 01:30', '2026-11-01T00:00:00+00:00', '2026-11-01T05:30:00+00:00'),
    ('America/New_York', 'daily 01:30', '2026-11-01T05:30:00+00:00', '2026-11-02T06:30:00+00:00'),
    ('America/New_York', 'daily 02:30', '2026-03-08T00:00:00+00:00', '2026-03-09T06:30:00+00:00'),
])
def test_local_recurrence(zone, recurrence, after, expected):
    from vsph_leads.operations.service import _parse_next_due
    assert _parse_next_due(recurrence, datetime.fromisoformat(after), zone) == datetime.fromisoformat(expected)


def test_invalid_timezone_rejected():
    from vsph_leads.operations.service import _parse_next_due
    with pytest.raises(ValueError, match='IANA'):
        _parse_next_due('daily 09:00', datetime.now(timezone.utc), 'Not/A_Zone')


def test_due_schedule_real_launch_and_repeat(tmp_path, monkeypatch):
    from vsph_leads.operations import service as operations
    db = seed_db(tmp_path)
    draft = make_draft(db)
    fixed = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(operations, '_now', lambda: fixed)
    with TestClient(create_app(db), base_url=BASE) as client:
        response = client.post('/api/operations/schedules', headers=headers(client), json={
            'campaign_id': draft.id, 'campaign_revision': draft.revision,
            'timezone': 'Asia/Kolkata', 'recurrence': 'daily 09:00'})
        assert response.status_code == 201, response.text
        schedule = response.json()
        assert datetime.fromisoformat(schedule['next_due']) == fixed.replace(hour=3, minute=30)
        monkeypatch.setattr(operations, '_now', lambda: fixed.replace(hour=3, minute=30))
        for count in (1, 0):
            response = client.post('/api/operations/schedules/run-due', headers=headers(client), json={})
            assert response.status_code == 200, response.text
            assert response.json()['processed'] == count
        response = client.get('/api/operations/schedules/' + schedule['id'], headers=headers(client))
        assert response.json()['last_outcome'] == 'launched'
        history = client.get('/api/operations/schedules/' + schedule['id'] + '/history', headers=headers(client)).json()
        assert len(history) == 1 and history[0]['campaign_run_id']
        assert history[0]['outcome'] == 'launched'
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM campaign_runs').fetchone() == (1,)
        assert conn.execute('SELECT COUNT(*) FROM campaign_activations').fetchone() == (1,)

def test_backup_preserves_real_browser_capture_and_validates_restore(tmp_path):
    import hashlib
    from vsph_leads.browser_audit.artifacts import Artifacts
    db = seed_db(tmp_path)
    http_path = '/api/companies/' + ASTER_ID + '/audits'
    browser_path = '/api/companies/' + ASTER_ID + '/browser-audits'
    with TestClient(create_app(db), base_url=BASE) as client:
        r = client.post(http_path, headers=headers(client), json={
            'confirmed': True, 'request_id': 'backup-http', 'fixture': 'healthy'})
        assert r.status_code == 200, r.text
        audit = r.json()
        r = client.post(browser_path, headers=headers(client), json={
            'confirmed': True, 'request_id': 'backup-browser', 'fixture': 'healthy',
            'http_audit_id': audit['id'], 'http_evidence_id': next(
                o['evidence_id'] for o in audit['observations'] if o['check_id'] == 'A-01')})
        assert r.status_code == 200, r.text
        browser = r.json()
        artifacts = [c['artifact'] for c in browser['captures']]
        assert artifacts
        r = client.post('/api/operations/backup', headers=headers(client), json={},
                        params={'backup_dir': str(tmp_path / 'backups')})
        assert r.status_code == 200, r.text
        backup = r.json()
        assert len(backup['artifact_manifest']) == len(artifacts)
        backup_db = Path(backup['database_path'])
        manifest = json.loads((backup_db.parent / 'manifest.json').read_text())
        assert manifest['artifact_manifest'] == backup['artifact_manifest']
        r = client.post('/api/operations/restore', headers=headers(client), json={},
                        params={'path': str(backup_db), 'confirm': False})
        assert r.status_code == 200, r.text
        staged = Path(r.json()['restored_to'])
        try:
            with TestClient(create_app(staged), base_url=BASE) as restored:
                for item in artifacts:
                    response = restored.get(browser_path + '/' + browser['id'] + '/artifacts/' + item['id'])
                    assert response.status_code == 200
                    assert hashlib.sha256(response.content).hexdigest() == item['sha256']
        finally:
            shutil.rmtree(staged.parent, ignore_errors=True)
        r = client.post('/api/operations/restore', headers=headers(client), json={},
                        params={'path': str(backup_db), 'confirm': True})
        assert r.status_code == 409
        path = Artifacts(backup_db).path(artifacts[0]['id'])
        path.write_bytes(b'corrupt')
        r = client.post('/api/operations/restore', headers=headers(client), json={},
                        params={'path': str(backup_db), 'confirm': False})
        assert r.status_code == 409
        path.unlink()
        r = client.post('/api/operations/restore', headers=headers(client), json={},
                        params={'path': str(backup_db), 'confirm': False})
        assert r.status_code == 404 or r.status_code == 409
        assert Artifacts(db).path(artifacts[0]['id']).is_file()


def test_worker_heartbeat_reports_recent_stale_and_stopped(tmp_path):
    from vsph_leads.durable_run.heartbeat import publish
    db = seed_db(tmp_path)
    engine = engine_for(db)
    try:
        svc = OperationsService(engine, DiscoveryService(engine))
        assert svc._check_worker().status == 'warn'
        publish(engine, 'test-worker', 'idle')
        assert svc._check_worker().status == 'ok'
        with engine.begin() as conn:
            conn.execute(text("UPDATE worker_heartbeats SET heartbeat_at=:old"),
                         {'old': (datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()})
        assert 'stale' in svc._check_worker().detail
        publish(engine, 'test-worker', 'stopped')
        assert svc._check_worker().detail == 'workers stopped'
    finally:
        engine.dispose()


def test_concurrent_scheduler_occurrence_has_single_run(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from vsph_leads.operations import service as operations
    db = seed_db(tmp_path)
    draft = make_draft(db)
    fixed = datetime(2026, 12, 11, tzinfo=timezone.utc)
    monkeypatch.setattr(operations, '_now', lambda: fixed)
    engine = engine_for(db)
    try:
        svc = OperationsService(engine, DiscoveryService(engine))
        schedule = svc.create_schedule(ScheduleCreate(campaign_id=draft.id,
            campaign_revision=draft.revision, timezone='UTC', recurrence='daily 02:00'))
    finally:
        engine.dispose()
    monkeypatch.setattr(operations, '_now', lambda: fixed.replace(hour=2))

    def process():
        campaigns = campaign_service(db)
        engine = campaigns.store.engine
        try:
            return OperationsService(engine, DiscoveryService(engine), campaigns).run_due_schedules()
        finally:
            engine.dispose()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: process(), range(2))) == [0, 1]
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM campaign_runs').fetchone() == (1,)
        assert conn.execute('SELECT COUNT(*) FROM schedule_occurrences WHERE schedule_id=?',
                            (schedule.id,)).fetchone() == (1,)
