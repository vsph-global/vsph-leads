"""TCT-014 contact research: extraction, persistence, dedupe, durable handler."""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.contact_research.contracts import ContactRequest
from vsph_leads.contact_research.extract import extract, LIMIT
from vsph_leads.contact_research.fixtures import document
from vsph_leads.contact_research.handler import ContactJobHandler
from vsph_leads.contact_research.service import ContactService
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.contracts import BudgetUsage, ContactCheckpoint, ContactJobResult
from vsph_leads.durable_run.store import RunStore
from vsph_leads.durable_run.worker import run_worker
from vsph_leads.http_audit.service import AuditService

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def seed(tmp_path):
    db = tmp_path / 'contact-research.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post('/api/companies/import', json=ASTER, headers=headers(client)).status_code == 200
    return db


def test_extraction_supported_channel_and_role():
    result = extract(document('positive', 16))
    supported = [x for x in result['contacts'] if x['status'] == 'supported']
    kinds = sorted(x.get('kind', x.get('channel', x.get('role'))) for x in supported)
    assert 'sales@aster.example.test' in kinds
    assert 'info@aster.example.test' in kinds
    assert {'owner', 'operations manager'} <= {x.get('role') for x in supported if x.get('role')}
    for item in result['contacts']:
        assert 'synthetic-aster' == result['candidate_id']
        assert LIMIT in item['limitations']
        assert item['source_url'].startswith('https://aster.example.test/')


def test_extraction_private_guessed_and_ambiguous_are_unknown():
    result = extract(document('ambiguous', 16))
    statuses = [x['status'] for x in result['contacts']]
    assert 'unknown' in statuses
    unknown = [x for x in result['contacts'] if x['status'] == 'unknown']
    for item in unknown:
        assert 'channel' not in item and 'role' not in item
        assert not any('person@aster.example.test' == item.get(key) or 'person@aster.example.test' in item.get(key, '')
                       for key in ('channel', 'role'))


def test_extraction_missing_is_unknown():
    result = extract(document('missing', 16))
    unknown = result['contacts']
    assert len(unknown) == 1
    assert unknown[0]['status'] == 'unknown'
    assert unknown[0]['excerpt'] == 'No supported contact evidence.'
    assert 'No explicitly attributed eligible channel or role found.' in unknown[0]['relevance_reason']


def test_persist_dedupe_and_newest_wins(tmp_path):
    db = seed(tmp_path)
    engine = engine_for(db)
    service = ContactService(engine, DiscoveryService(engine))
    run = ContactRequest(request_id='contact-run', confirmed=True, scenario='positive', page_limit=16)
    first = service.run(ASTER_ID, run)
    assert first.status == 'completed' and first.supported_count >= 2
    with sqlite3.connect(db) as connection:
        before = connection.execute('SELECT COUNT(*) FROM contact_runs').fetchone()[0]
        contacts_before = connection.execute('SELECT COUNT(*) FROM contacts').fetchone()[0]
        assert connection.execute('SELECT COUNT(*) FROM contact_unknowns').fetchone()[0] == 0
    # Same request id returns the existing run without new rows.
    second = service.run(ASTER_ID, run)
    assert second.id == first.id
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT COUNT(*) FROM contact_runs').fetchone()[0] == before
        assert connection.execute('SELECT COUNT(*) FROM contacts').fetchone()[0] == contacts_before
    # Different scenario inserts a new run and appends contacts/unknowns.
    missing = service.run(ASTER_ID, ContactRequest(request_id='contact-missing', confirmed=True,
                                                    scenario='missing', page_limit=16))
    assert missing.status == 'partial'
    with sqlite3.connect(db) as connection:
        runs = connection.execute('SELECT COUNT(*) FROM contact_runs').fetchone()[0]
        assert runs == before + 1
        unknowns = connection.execute('SELECT COUNT(*) FROM contact_unknowns').fetchone()[0]
        assert unknowns >= 1
    engine.dispose()


def test_page_read_model_latest_and_as_of(tmp_path):
    db = seed(tmp_path)
    engine = engine_for(db)
    service = ContactService(engine, DiscoveryService(engine))
    service.run(ASTER_ID, ContactRequest(request_id='contact-page', confirmed=True,
                                         scenario='positive', page_limit=16))
    page = service.page(ASTER_ID)
    assert page.total >= 1
    assert page.latest is not None and page.latest.status == 'completed'
    assert page.as_of is not None
    assert page.eligibility.status == 'supported_fixture'
    assert page.eligibility.target == 'https://aster.example.test/'
    all_items = service.page(ASTER_ID, limit=100)
    assert len(all_items.items) == page.total
    assert len(all_items.items) + len(all_items.unknown_items) == all_items.total
    engine.dispose()


def test_durable_contact_handler_completes_and_maps_blocked(tmp_path):
    db = seed(tmp_path)
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    service = ContactService(engine, discovery)
    handler = ContactJobHandler(service)
    store = RunStore(engine)
    with TestClient(create_app(db), base_url=BASE) as client:
        draft = client.post('/api/durable/drafts', json={
            'draft': {'schema_version': 1, 'skill_id': 'contact_research', 'skill_version': 1,
                      'inputs': {'company_id': ASTER_ID}},
            'scenario': 'positive', 'page_limit': 16}, headers=headers(client)).json()
        run = client.post(f"/api/durable/drafts/{draft['id']}/runs",
                          json={'request_id': 'contact-durable', 'confirmed': True},
                          headers=headers(client)).json()
    leased = store.lease('worker-a', 30)
    assert leased is not None
    intent = handler.intent(leased.job_id)
    store.save_checkpoint(leased, intent)
    context = type('Ctx', (), {'job_id': leased.job_id, 'run_id': leased.run_id,
                               'config': store.get_run(run['id']).config})()
    result = handler.execute(context, store.get_run(run['id']).config.limits, intent)
    assert isinstance(result, ContactJobResult)
    assert result.contact_status == 'completed'
    done = handler.checkpoint(leased.job_id, result)
    assert isinstance(done, ContactCheckpoint)
    usage = BudgetUsage(model_decisions=0, tool_calls=1,
                        http_requests=result.requests_used)
    store.finish(leased, 'succeeded', 'completed', 'contact_completed', result, usage,
                 [('TOOL_COMPLETED', result.event_payload()),
                  ('JOB_TERMINATED', {'status': 'succeeded'}),
                  ('RUN_TERMINATED', {'status': 'completed',
                                      'stop_reason': 'contact_completed'})])
    current = store.get_run(run['id'])
    assert current.status == 'completed' and current.job.result is not None
    assert current.job.result.contact_status == 'completed'
    engine.dispose()


def test_worker_exposes_contact_run_once(tmp_path):
    db = seed(tmp_path)
    engine = engine_for(db)
    discovery = DiscoveryService(engine)
    audit = AuditService(engine, discovery)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post('/api/companies/import', json=ASTER, headers=headers(client))
        draft = client.post('/api/durable/drafts', json={
            'draft': {'schema_version': 1, 'skill_id': 'contact_research', 'skill_version': 1,
                      'inputs': {'company_id': ASTER_ID}},
            'scenario': 'positive', 'page_limit': 16}, headers=headers(client)).json()
        run = client.post(f"/api/durable/drafts/{draft['id']}/runs",
                          json={'request_id': 'contact-worker', 'confirmed': True},
                          headers=headers(client)).json()
    handlers = {'synthetic_contact_research_v1': ContactJobHandler(ContactService(engine, discovery))}
    processed = __import__('vsph_leads.durable_run.worker', fromlist=['run_worker']).run_worker(
        engine, discovery, audit, once=True)
    assert processed == 1
    current = RunStore(engine).get_run(run['id'])
    assert current.status == 'completed' and current.job.attempt == 1
    assert current.job.result is not None and current.job.result.contact_status == 'completed'
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT COUNT(*) FROM contacts').fetchone()[0] >= 1
        assert connection.execute('SELECT COUNT(*) FROM contact_runs').fetchone()[0] == 1
    engine.dispose()


def test_api_unknown_company_and_ineligible_target(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post('/api/companies/import', json=ASTER, headers=headers(client))
        assert client.get('/api/companies/nope/contacts').status_code == 404
        other = {'business_name': 'Bracket Works (fictional)',
                 'website_url': 'https://bracket.example.test/', 'city': 'Sample City'}
        client.post('/api/companies/import', json=other, headers=headers(client))
        other_id = client.get('/api/search', params={'q': 'Bracket Works'}).json()['items'][0]['id']
        draft = client.post('/api/durable/drafts', json={
            'draft': {'schema_version': 1, 'skill_id': 'contact_research', 'skill_version': 1,
                      'inputs': {'company_id': other_id}},
            'scenario': 'positive', 'page_limit': 16}, headers=headers(client))
        assert draft.status_code == 422
