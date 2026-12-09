"""Campaign persistence tests using only isolated synthetic SQLite workspaces."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vsph_leads.campaign_journey.configuration import CampaignDraftRequest
from vsph_leads.campaign_journey.store import CampaignConflict, CampaignInvalid, CampaignStore, QueueRequest
from vsph_leads.db import REVISION, ROOT, engine_for, initialize, require_initialized
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.skill_draft.registry import DraftRequest


def request(name='Campaign fixture', query='forge'):
    return CampaignDraftRequest(name=name, skill=DraftRequest(
        schema_version=1, skill_id='opportunity_finder', skill_version=1,
        inputs={'query': query, 'candidate_limit': 4}))


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / 'campaign.sqlite3'
    initialize(path)
    engine = engine_for(path)
    try:
        require_initialized(engine)
        yield path, engine
    finally:
        engine.dispose()


def test_save_reopen_edit_and_page_do_not_execute(workspace):
    _, engine = workspace
    store = CampaignStore(engine)
    original = store.create_draft(request())
    assert original.revision == 1
    assert CampaignStore(engine).get_draft(original.id) == original
    edited = store.edit_draft(original.id, 1, request('Changed'))
    assert edited.revision == 2 and edited.request.name == 'Changed'
    assert store.edit_draft(original.id, 2, request('Changed')) == edited
    with pytest.raises(CampaignConflict):
        store.edit_draft(original.id, 1, request('Stale'))
    assert store.list_drafts() == ([edited], 1)
    with engine.connect() as conn:
        for table in ('campaign_runs', 'source_runs', 'runs', 'jobs'):
            assert conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() == 0


def test_invalid_edit_preserves_saved_revision(workspace):
    _, engine = workspace
    store = CampaignStore(engine)
    saved = store.create_draft(request())
    with pytest.raises(CampaignInvalid):
        store.edit_draft(saved.id, 1, request(query=' '))
    assert store.get_draft(saved.id) == saved


def test_internal_snapshot_is_frozen_idempotent_and_not_dispatched(workspace):
    _, engine = workspace
    store = CampaignStore(engine)
    saved = store.create_draft(request())
    spec = QueueRequest(request_id='one', draft_revision=1, confirmed=True)
    with pytest.raises(CampaignConflict):
        store._record_queued_snapshot(saved.id, QueueRequest(request_id='one', draft_revision=1))
    queued = store._record_queued_snapshot(saved.id, spec)
    assert queued.status == 'queued' and queued.config.query == 'forge'
    assert (queued.deadline_at - queued.created_at).total_seconds() == 3600
    store.edit_draft(saved.id, 1, request(query='blocked'))
    assert store._record_queued_snapshot(saved.id, spec) == queued
    assert store.get_run(queued.id) == queued
    with pytest.raises(CampaignConflict):
        store._record_queued_snapshot(saved.id, QueueRequest(request_id='one', draft_revision=2, confirmed=True))
    with pytest.raises(CampaignConflict):
        store._record_queued_snapshot(saved.id, QueueRequest(request_id='two', draft_revision=1, confirmed=True))
    with engine.connect() as conn:
        for table in ('source_runs', 'runs', 'jobs'):
            assert conn.execute(text(f'SELECT count(*) FROM {table}')).scalar_one() == 0


def test_concurrent_launch_keys_and_stale_edit(workspace):
    _, engine = workspace
    saved = CampaignStore(engine).create_draft(request())
    spec = QueueRequest(request_id='stable', draft_revision=1, confirmed=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: CampaignStore(engine)._record_queued_snapshot(saved.id, spec), range(4)))
    assert len({r.id for r in results}) == 1
    def edit(i):
        try:
            CampaignStore(engine).edit_draft(saved.id, 1, request(name=f'Edit {i}'))
            return True
        except CampaignConflict:
            return False
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(edit, range(4))) == 1


def test_database_blocks_snapshot_mutation_and_orphan_candidates(workspace):
    _, engine = workspace
    store = CampaignStore(engine)
    saved = store.create_draft(request())
    run = store._record_queued_snapshot(saved.id, QueueRequest(request_id='one', draft_revision=1, confirmed=True))
    with pytest.raises(IntegrityError, match='immutable'):
        with engine.begin() as conn:
            conn.execute(text("UPDATE campaign_runs SET snapshot_json = '{}' WHERE id = :id"), {'id': run.id})
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO campaign_candidates (campaign_run_id, company_id, position, status, created_at, updated_at)
                VALUES (:id, 'missing', 0, 'pending', :now, :now)
            """), dict(id=run.id, now=run.created_at.isoformat()))
    with engine.begin() as conn:
        conn.execute(text("UPDATE campaign_runs SET status = 'cancelled' WHERE id = :id"), {'id': run.id})
    with pytest.raises(IntegrityError, match='immutable'):
        with engine.begin() as conn:
            conn.execute(text("UPDATE campaign_runs SET status = 'queued' WHERE id = :id"), {'id': run.id})


def test_upgrade_from_0008_and_restore_preupgrade_backup(tmp_path):
    path, backup, restored = (tmp_path / name for name in ('old.sqlite3', 'backup.sqlite3', 'restored.sqlite3'))
    engine = engine_for(path)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            cfg = Config(str(ROOT / 'alembic.ini'))
            cfg.set_main_option('script_location', str(ROOT / 'migrations').replace('%', '%%'))
            cfg.attributes['connection'] = conn
            command.upgrade(cfg, '0008_review_collections')
            conn.commit()
        original = DiscoveryService(engine).import_seed(Seed(business_name='Historical fictional business')).business
    finally:
        engine.dispose()
    with closing(sqlite3.connect(path)) as src, closing(sqlite3.connect(backup)) as dst:
        src.backup(dst)
    initialize(path)
    engine = engine_for(path)
    try:
        require_initialized(engine)
        assert DiscoveryService(engine).get(original.id) == original
        CampaignStore(engine).create_draft(request())
    finally:
        engine.dispose()
    with closing(sqlite3.connect(backup)) as src, closing(sqlite3.connect(restored)) as dst:
        src.backup(dst)
    initialize(restored)
    engine = engine_for(restored)
    try:
        require_initialized(engine)
        assert DiscoveryService(engine).get(original.id) == original
        assert CampaignStore(engine).list_drafts() == ([], 0)
    finally:
        engine.dispose()
    for db in (path, restored):
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
            assert conn.execute('SELECT version_num FROM alembic_version').fetchone() == (REVISION,)
