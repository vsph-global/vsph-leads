"""Seed persistence regressions on the upgraded source-discovery schema.
Run with the application test suite.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3
from threading import Barrier

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError
from vsph_leads.db import engine_for, initialize, require_initialized
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService

SEED = Seed(business_name='Recovery fixture', website_url='https://recovery.example.test/', attribution='Synthetic recovery test')


def import_one(db, seed=SEED):
    engine = engine_for(db)
    try:
        require_initialized(engine)
        return DiscoveryService(engine).import_seed(seed)
    finally:
        engine.dispose()


def read_page(db):
    engine = engine_for(db)
    try:
        require_initialized(engine)
        return DiscoveryService(engine).search()
    finally:
        engine.dispose()


def assert_integrity(db, expected):
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
        assert conn.execute('SELECT version_num FROM alembic_version').fetchall() == [('0006_contact_research',)]
        for table in ('companies', 'seed_evidence'):
            assert conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone() == (expected,)


def test_backup_restore_preserves_identity_and_evidence(tmp_path):
    db, backup, restored = (tmp_path / x for x in ('source.db', 'backup.db', 'restored.db'))
    initialize(db)
    first = import_one(db)
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst:
        src.backup(dst)
    import_one(db, Seed(business_name='After snapshot'))
    with closing(sqlite3.connect(backup)) as src, closing(sqlite3.connect(restored)) as dst:
        src.backup(dst)
    initialize(restored)
    assert read_page(restored).items == [first.business]
    retry = import_one(restored)
    assert not retry.created and retry.business == first.business
    assert_integrity(restored, 1)
    assert_integrity(db, 2)


def test_concurrent_duplicate_imports(tmp_path):
    db = tmp_path / 'concurrent.db'
    initialize(db)
    start = Barrier(8, timeout=15)
    def worker(_):
        start.wait()
        return import_one(db)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(8)))
    assert sum(r.created for r in results) == 1
    assert all(r.business == results[0].business for r in results)
    assert read_page(db).items == [results[0].business]
    assert_integrity(db, 1)


def test_concurrent_distinct_imports(tmp_path):
    db = tmp_path / 'distinct.db'
    initialize(db)
    start = Barrier(8, timeout=15)
    def worker(i):
        start.wait()
        return import_one(db, Seed(business_name='Same fictional name', city=f'Synthetic city {i}'))
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(8)))
    assert all(r.created for r in results)
    assert len({r.business.id for r in results}) == 8
    assert read_page(db).total == 8
    assert_integrity(db, 8)


def test_failed_evidence_insert_rolls_back_and_retry_recovers(tmp_path):
    db = tmp_path / 'rollback.db'
    initialize(db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("CREATE TRIGGER test_reject_evidence BEFORE INSERT ON seed_evidence BEGIN SELECT RAISE(ABORT, 'synthetic fault'); END")
        conn.commit()
    with pytest.raises(IntegrityError, match='synthetic fault'):
        import_one(db)
    assert read_page(db).total == 0
    assert_integrity(db, 0)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute('DROP TRIGGER test_reject_evidence')
        conn.commit()
    assert import_one(db).created
    assert not import_one(db).created
    assert_integrity(db, 1)


def test_writer_timeout_recovery(tmp_path):
    db = tmp_path / 'locked.db'
    initialize(db)
    with closing(sqlite3.connect(db)) as blocker:
        blocker.execute('BEGIN IMMEDIATE')
        try:
            with pytest.raises(OperationalError, match='database is locked'):
                import_one(db)
        finally:
            blocker.rollback()
    assert_integrity(db, 0)
    assert import_one(db).created
    assert_integrity(db, 1)


def test_orphan_evidence_rejected(tmp_path):
    db = tmp_path / 'orphan.db'
    initialize(db)
    engine = engine_for(db)
    try:
        with pytest.raises(IntegrityError, match='FOREIGN KEY'):
            with engine.begin() as conn:
                conn.exec_driver_sql("INSERT INTO seed_evidence(id, company_id, attribution, observed_at) VALUES ('missing-evidence','missing-company','Synthetic','2026-12-08T00:00:00Z')")
    finally:
        engine.dispose()
    assert_integrity(db, 0)
