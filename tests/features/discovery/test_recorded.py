from concurrent.futures import ThreadPoolExecutor
import sqlite3

from fastapi.testclient import TestClient
from vsph_leads.app import create_app
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.discovery.source import SourceRequest

BASE = 'http://127.0.0.1:8765'


def test_recorded_roundtrip(tmp_path):
    db = tmp_path / 'workspace.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        req = {'query': '  FORGE  ', 'confirmed': True}
        first = client.post('/api/companies/discover', json=req, headers=headers)
        assert first.status_code == 200
        assert first.json()['status'] == 'ok'
        page = client.get('/api/companies', params={'q': 'forge'}).json()
        assert page['total'] == 2
        assert {len(c['source_details']['observations']) for c in page['items']} == {1, 2}
        assert len({c['id'] for c in page['items']}) == 2
        assert client.post('/api/companies/discover', json=req, headers=headers).json() == first.json()
        assert client.get('/api/companies', params={'q': 'forge'}).json() == page
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.get('/api/companies', params={'q': 'forge'}).json() == page


def test_policy_statuses_and_bounds(tmp_path):
    db = tmp_path / 'policy.db'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        h = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        def run(query, **extra):
            r = client.post('/api/companies/discover', json={'query': query, 'confirmed': True, **extra}, headers=h)
            assert r.status_code == 200
            return r.json()
        assert run('forge', confirmed=False)['status'] == 'policy_denied'
        assert run('forge', source_id='live-source')['requests_used'] == 0
        assert run('forge', request_limit=0)['status'] == 'quota_exhausted'
        for query, status in [('empty', 'empty'), ('blocked', 'blocked'), ('quota', 'quota_exhausted'), ('error', 'error'), ('unknown', 'unknown'), ('not recorded', 'unknown')]:
            result = run(query)
            assert result['status'] == status and result['company_ids'] == []
        assert client.get('/api/companies').json()['total'] == 0
        assert client.post('/api/companies/discover', json={'query': 'forge', 'confirmed': True}).status_code == 403
        assert client.post('/api/companies/discover', json={'query': 'forge', 'confirmed': True}, headers={**h, 'Origin': 'https://evil.test'}).status_code == 403
        for bad in [{'candidate_limit': 21}, {'request_limit': 2}, {'query': ' '}, {'source_id': 1}, {'confirmed': 'true'}, {'arbitrary_record': {}}]:
            assert client.post('/api/companies/discover', json={'query': 'forge', 'confirmed': True, **bad}, headers=h).status_code == 422
        assert run('forge', cursor=20)['status'] == 'error'
        assert run('forge', city='no match')['status'] == 'empty'
        partial = run('partial')
        assert partial['status'] == 'partial' and partial['candidate_count'] == 1 and len(partial['rejections']) == 1
        assert run('missing website')['candidate_count'] == 1
        missing = client.get('/api/companies', params={'q': 'Sample Tools'}).json()['items'][0]
        assert missing['website_url'] is None and missing['source_details']['website_resolution'] == 'not_discovered'


def test_alias_conflicts_and_history(tmp_path):
    db = tmp_path / 'history.db'
    initialize(db)
    engine = engine_for(db)
    try:
        service = DiscoveryService(engine)
        first = service.discover(SourceRequest(query='forge', confirmed=True))
        company = service.get(first.company_ids[0])
        assert company.source_details.identity_resolution == 'source_linked'
        assert company.source_details.website_resolution == 'candidate_unverified'
        assert company.id != company.source_details.observations[0].candidate_id
        assert len(company.source_details.observations) == 2
        assert {o.external_id for o in company.source_details.observations} == {'forge-001', 'forge-alias'}
        assert all(o.company_id == company.id and o.observed_at.utcoffset().total_seconds() == 0 for o in company.source_details.observations)
        refresh = service.discover(SourceRequest(query='forge refresh', confirmed=True))
        assert refresh.company_ids == [company.id]
        updated = service.get(company.id)
        assert updated.source_details.identity_resolution == 'ambiguous'
        assert updated.source_details.website_resolution == 'ambiguous'
        assert len(updated.source_details.observations) == 3
        assert {o.id for o in company.source_details.observations} < {o.id for o in updated.source_details.observations}
        conflict = service.discover(SourceRequest(query='alias conflict', confirmed=True))
        assert conflict.company_ids[0] not in first.company_ids
        assert service.get(conflict.company_ids[0]).source_details.identity_resolution == 'ambiguous'
        assert service.search('forge').total == 3
    finally:
        engine.dispose()


def test_paginated_and_unresolved_alias(tmp_path):
    db = tmp_path / 'paging.db'
    initialize(db)
    engine = engine_for(db)
    try:
        service = DiscoveryService(engine)
        first = service.discover(SourceRequest(query='forge', confirmed=True, candidate_limit=1))
        assert first.status == 'partial' and first.next_cursor == 1
        second = service.discover(SourceRequest(query='forge', confirmed=True, cursor=1, candidate_limit=1))
        assert second.company_ids == first.company_ids and second.next_cursor == 2
        third = service.discover(SourceRequest(query='forge', confirmed=True, cursor=2, candidate_limit=1))
        assert third.status == 'ok' and third.next_cursor is None and third.company_ids != first.company_ids
        assert service.search().total == 2
    finally:
        engine.dispose()
    db2 = tmp_path / 'out-of-order.db'
    initialize(db2)
    engine = engine_for(db2)
    try:
        service = DiscoveryService(engine)
        alias = service.discover(SourceRequest(query='forge', confirmed=True, cursor=1, candidate_limit=1))
        assert service.get(alias.company_ids[0]).source_details.identity_resolution == 'ambiguous'
        service.discover(SourceRequest(query='forge', confirmed=True))
        assert service.search().total == 3  # no silent destructive merge of existing identities
        assert service.get(alias.company_ids[0]).source_details.identity_resolution == 'ambiguous'
    finally:
        engine.dispose()


def test_concurrent_recorded_replay_and_restore(tmp_path):
    from contextlib import closing
    from threading import Barrier
    db = tmp_path / 'concurrent.db'
    initialize(db)
    barrier = Barrier(8, timeout=15)
    def replay(_):
        engine = engine_for(db)
        try:
            barrier.wait()
            return DiscoveryService(engine).discover(SourceRequest(query='forge', confirmed=True))
        finally:
            engine.dispose()
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(replay, range(8)))
    assert all(result == results[0] for result in results)
    backup = tmp_path / 'backup.db'
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst:
        assert src.execute('SELECT COUNT(*) FROM companies').fetchone() == (2,)
        assert src.execute('SELECT COUNT(*) FROM source_records').fetchone() == (3,)
        assert src.execute('SELECT COUNT(*) FROM source_observations').fetchone() == (3,)
        assert src.execute('SELECT COUNT(*) FROM source_runs').fetchone() == (1,)
        src.backup(dst)
    initialize(backup)
    engine = engine_for(backup)
    try:
        service = DiscoveryService(engine)
        assert service.discover(SourceRequest(query='forge', confirmed=True)) == results[0]
        assert service.search().total == 2
    finally:
        engine.dispose()
    with closing(sqlite3.connect(backup)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert conn.execute('PRAGMA foreign_key_check').fetchall() == []


def test_migrate_existing_0001_and_preserve_seed(tmp_path):
    from alembic import command
    from alembic.config import Config
    from vsph_leads.db import ROOT, require_initialized
    from vsph_leads.discovery.contracts import Seed
    from sqlalchemy import text
    import json
    db = tmp_path / 'legacy.db'
    engine = engine_for(db)
    # Actual legacy migration and golden TCT-003 record; no rewritten migration.
    fixture = json.loads((ROOT / 'tests/contracts/import-result.json').read_text())['business']
    with engine.begin() as connection:
        config = Config(str(ROOT / 'alembic.ini'))
        config.set_main_option('script_location', str(ROOT / 'migrations').replace('%', '%%'))
        config.attributes['connection'] = connection
        command.upgrade(config, '0001_seed')
        connection.execute(text('INSERT INTO companies(id,business_name,website_url,industry,city,region,country) VALUES(:id,:business_name,:website_url,:industry,:city,:region,:country)'), fixture)
        connection.execute(text('INSERT INTO seed_evidence(id,company_id,source_url,attribution,observed_at) VALUES(:id,:company_id,:source_url,:attribution,:observed_at)'), fixture['evidence'][0])
    engine.dispose()
    initialize(db)
    initialize(db)
    engine = engine_for(db)
    try:
        require_initialized(engine)
        service = DiscoveryService(engine)
        assert service.get(fixture['id']).model_dump(mode='json') == fixture
        seed = Seed.model_validate_json((ROOT / 'tests/contracts/seed.json').read_text())
        assert service.import_seed(seed).created is False
        service.discover(SourceRequest(query='forge', confirmed=True))
        assert service.search().total == 3
        assert service.get(fixture['id']).model_dump(mode='json') == fixture
    finally:
        engine.dispose()


def test_atomic_failure_retry_and_orphan_rejection(tmp_path):
    from contextlib import closing
    from sqlalchemy.exc import IntegrityError
    import pytest
    db = tmp_path / 'failure.db'
    initialize(db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("CREATE TRIGGER reject_observation BEFORE INSERT ON source_observations WHEN NEW.payload_json LIKE '%forge-002%' BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        conn.commit()
    engine = engine_for(db)
    try:
        service = DiscoveryService(engine)
        with pytest.raises(IntegrityError, match='synthetic failure'):
            service.discover(SourceRequest(query='forge', confirmed=True))
        assert service.search().total == 0
        with engine.begin() as connection:
            assert connection.exec_driver_sql('SELECT COUNT(*) FROM source_runs').scalar_one() == 0
            assert connection.exec_driver_sql('SELECT COUNT(*) FROM source_records').scalar_one() == 0
            connection.exec_driver_sql('DROP TRIGGER reject_observation')
        assert service.discover(SourceRequest(query='forge', confirmed=True)).candidate_count == 3
        with pytest.raises(IntegrityError, match='FOREIGN KEY'):
            with engine.begin() as connection:
                connection.exec_driver_sql("INSERT INTO source_records(id,source_id,external_id,company_id) VALUES('orphan','synthetic','orphan','missing')")
        with pytest.raises(IntegrityError, match='FOREIGN KEY'):
            with engine.begin() as connection:
                connection.exec_driver_sql("INSERT INTO source_observations(id,record_id,run_id,payload_json,observed_at,resolution_note) VALUES('orphan','missing','missing','{}','2026-12-08T00:00:00Z','test')")
    finally:
        engine.dispose()


def test_cli_api_same_logic(tmp_path, capsys):
    from vsph_leads.cli import main
    import json
    db = tmp_path / 'cli.db'
    initialize(db)
    assert main(['--db', str(db), 'discover-recorded', 'forge', '--confirm']) == 0
    result = json.loads(capsys.readouterr().out)
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        assert client.post('/api/companies/discover', json={'query': 'forge', 'confirmed': True}, headers=headers).json() == result
    assert main(['--db', str(db), 'discover-recorded', 'blocked', '--confirm']) == 3
    assert json.loads(capsys.readouterr().out)['status'] == 'blocked'


def test_website_hint_and_record_validation(tmp_path):
    from pydantic import ValidationError
    import pytest
    from vsph_leads.discovery.source import RecordedCandidate
    engine = engine_for(tmp_path / 'normalize.db')
    try:
        initialize(tmp_path / 'normalize.db')
        service = DiscoveryService(engine)
        result = service.discover(SourceRequest(query='forge', confirmed=True))
        linked = service.get(result.company_ids[0])
        assert {o.website_url for o in linked.source_details.observations} == {'https://shared.example.test/'}
        assert {o.website_hint_status for o in linked.source_details.observations} == {'candidate_unverified'}
        result = service.discover(SourceRequest(query='invalid website', confirmed=True))
        assert result.status == 'partial' and result.candidate_count == 1
        invalid = service.get(result.company_ids[0])
        assert invalid.website_url is None
        assert invalid.source_details.observations[0].website_hint_status == 'invalid_website'
        fields = dict(external_id='sample', business_name='Fictional', source_url='https://source.example.test/', observed_at='2026-12-04T09:15:00Z')
        for bad in [{'source_url': 'https://example.org/'}, {'observed_at': '2026-12-04T09:15:00'}, {'alias_of': 'sample'}]:
            with pytest.raises(ValidationError):
                RecordedCandidate.model_validate({**fields, **bad})
    finally:
        engine.dispose()


def test_recorded_contract_fixture(tmp_path):
    from pathlib import Path
    import json
    db = tmp_path / 'contract.db'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}
        result = client.post('/api/companies/discover', headers=headers, json={'query': 'forge', 'confirmed': True}).json()
        actual = client.get('/api/companies/' + result['company_ids'][0]).json()
        expected = json.loads((Path(__file__).parent / 'fixtures/recorded-company.json').read_text(encoding='utf-8'))
        assert actual == expected
        assert actual['identity_status'] == 'unresolved' and actual['evidence'] == []
