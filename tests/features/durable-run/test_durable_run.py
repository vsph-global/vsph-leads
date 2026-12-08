"""TCT-011 API: frozen draft, idempotent start, persisted events, honest states."""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import initialize

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'
DRAFT = {'schema_version': 1, 'skill_id': 'website_audit', 'skill_version': 1,
         'inputs': {'company_id': ASTER_ID}}
OTHER = {'business_name': 'Bracket Works (fictional)',
         'website_url': 'https://bracket.example.test/', 'industry': 'Manufacturing',
         'city': 'Sample City', 'region': 'North', 'country': 'Fictionland'}


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


@pytest.fixture
def seeded(tmp_path):
    db = tmp_path / 'durable-run.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post('/api/companies/import', json=ASTER, headers=headers(client)).status_code == 200
        assert client.post('/api/companies/import', json=OTHER, headers=headers(client)).status_code == 200
    return db


def body(draft=DRAFT, fixture='healthy', request_limit=8):
    return {'draft': draft, 'fixture': fixture, 'request_limit': request_limit}


def save(client, **kwargs):
    return client.post('/api/durable/drafts', json=body(**kwargs), headers=headers(client))


def start(client, draft_id, request_id='start-one', confirmed=True):
    return client.post(f'/api/durable/drafts/{draft_id}/runs',
                       json={'request_id': request_id, 'confirmed': confirmed},
                       headers=headers(client))


def test_draft_is_frozen_reusable_and_does_not_start(seeded):
    with TestClient(create_app(seeded), base_url=BASE) as client:
        response = save(client)
        assert response.status_code == 201, response.text
        draft = response.json()
        assert draft['company_id'] == ASTER_ID
        assert draft['config']['handler'] == 'synthetic_http_audit_v1'
        assert draft['config']['fixture'] == 'healthy'
        assert draft['config']['request_limit'] == 8
        assert draft['config']['limits'] == {'model_decisions': 0, 'tool_calls': 1,
                                             'http_requests': 8}
        assert draft['config']['website_target'] == 'https://aster.example.test/'

        repeat = save(client)
        assert repeat.status_code == 201 and repeat.json()['id'] == draft['id']
        assert client.get(f"/api/durable/drafts/{draft['id']}").json() == draft
        listed = client.get(f'/api/durable/companies/{ASTER_ID}/drafts').json()
        assert listed['total'] == 1 and listed['items'] == [draft]

        runs = client.get(f'/api/durable/companies/{ASTER_ID}/runs').json()
        assert runs == {'items': [], 'total': 0, 'limit': 20, 'offset': 0}

    with sqlite3.connect(seeded) as connection:
        assert connection.execute('SELECT COUNT(*) FROM run_drafts').fetchone()[0] == 1
        assert connection.execute('SELECT COUNT(*) FROM runs').fetchone()[0] == 0


def test_invalid_or_ineligible_drafts_are_rejected(seeded):
    with TestClient(create_app(seeded), base_url=BASE) as client:
        cases = [
            body(draft={**DRAFT, 'skill_id': 'business_discovery',
                        'inputs': {'query': 'forge'}}),
            body(draft={**DRAFT, 'inputs': {'company_id': 'missing'}}),
            body(draft={**DRAFT, 'inputs': {'company_id': OTHER['business_name']}}),
        ]
        for payload in cases:
            assert client.post('/api/durable/drafts', json=payload,
                               headers=headers(client)).status_code == 422, payload
        other = client.get('/api/search', params={'q': 'Bracket Works'}).json()['items'][0]
        payload = body(draft={**DRAFT, 'inputs': {'company_id': other['id']}})
        response = client.post('/api/durable/drafts', json=payload, headers=headers(client))
        assert response.status_code == 422
        assert client.post('/api/durable/drafts', json=body(request_limit=13),
                           headers=headers(client)).status_code == 422
        assert client.post('/api/durable/drafts', json=body(fixture='live'),
                           headers=headers(client)).status_code == 422


def test_start_requires_confirmation_and_is_idempotent(seeded):
    with TestClient(create_app(seeded), base_url=BASE) as client:
        draft_id = save(client).json()['id']
        assert start(client, draft_id, confirmed=False).status_code == 409
        assert client.get(f'/api/durable/companies/{ASTER_ID}/runs').json()['total'] == 0

        first = start(client, draft_id)
        assert first.status_code == 202, first.text
        run = first.json()
        assert run['status'] == 'queued' and run['stop_reason'] is None
        assert run['job']['state'] == 'queued' and run['job']['attempt'] == 0
        assert run['last_sequence'] == 1

        same = start(client, draft_id).json()
        assert same['id'] == run['id'] and same['last_sequence'] == 1
        assert client.get(f'/api/durable/companies/{ASTER_ID}/runs').json()['total'] == 1

        # No worker has run: the only persisted event is RUN_QUEUED, not progress.
        batch = client.app.state.durable_run.events(run['id'], 0)
        assert [event.event_type for event in batch.items] == ['RUN_QUEUED']
        assert batch.status == 'queued' and not batch.terminal

        second = start(client, draft_id, request_id='start-two').json()
        assert second['id'] != run['id']
        assert client.get(f'/api/durable/companies/{ASTER_ID}/runs').json()['total'] == 2

        cancelled = client.post(f"/api/durable/runs/{run['id']}/cancel", json={},
                                headers=headers(client)).json()
        assert cancelled['status'] == 'cancelled'
        assert cancelled['stop_reason'] == 'cancelled_by_user'
        assert cancelled['completed_at'] is not None
        again = client.post(f"/api/durable/runs/{run['id']}/cancel", json={},
                            headers=headers(client)).json()
        assert again == cancelled
        assert start(client, draft_id).json() == cancelled


def test_unknown_resources_and_bad_ids(seeded):
    with TestClient(create_app(seeded), base_url=BASE) as client:
        assert client.get('/api/durable/drafts/nope').status_code == 404
        assert client.get('/api/durable/runs/nope').status_code == 404
        assert client.post('/api/durable/runs/nope/cancel', json={},
                           headers=headers(client)).status_code == 404
        assert client.get('/api/durable/companies/nope/runs').status_code == 404
        assert client.get('/api/durable/runs/nope/events').status_code == 404
        assert client.post('/api/durable/drafts/nope/runs',
                           json={'request_id': 'x' * 81, 'confirmed': True},
                           headers=headers(client)).status_code == 422
        assert client.post('/api/durable/drafts/nope/runs',
                           json={'request_id': 'bad id', 'confirmed': True},
                           headers=headers(client)).status_code == 422
        assert client.post('/api/durable/drafts/nope/runs',
                           json={'request_id': 'valid-id', 'confirmed': True},
                           headers=headers(client)).status_code == 404


def test_sse_replays_persisted_events_after_terminal(seeded):
    with TestClient(create_app(seeded), base_url=BASE) as client:
        draft_id = save(client).json()['id']
        run = start(client, draft_id).json()
        client.post(f"/api/durable/runs/{run['id']}/cancel", json={}, headers=headers(client))
        url = f"/api/durable/runs/{run['id']}/events"
        with client.stream('GET', url) as response:
            assert response.status_code == 200
            assert response.headers['content-type'].startswith('text/event-stream')
            replay = ''.join(response.iter_text())
        assert 'id: 1\nevent: RUN_QUEUED' in replay
        assert 'event: RUN_TERMINATED' in replay
        assert replay.rstrip().endswith('event: end\ndata: {}')

        with client.stream('GET', url, params={'after': 2}) as response:
            tail = ''.join(response.iter_text())
        assert 'event: RUN_QUEUED' not in tail
        assert 'event: RUN_TERMINATED' in tail
        assert 'id: 2\n' not in tail and 'id: 3\n' in tail

        with client.stream('GET', url, headers={'Last-Event-ID': '2'}) as response:
            tail = ''.join(response.iter_text())
        assert 'id: 1\n' not in tail and 'event: RUN_TERMINATED' in tail


def test_schema_is_additive_and_wal_is_enabled(seeded):
    with sqlite3.connect(seeded) as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {'run_drafts', 'runs', 'jobs', 'run_events'} <= tables
        assert connection.execute('PRAGMA journal_mode').fetchone()[0].lower() == 'wal'
        assert connection.execute('PRAGMA foreign_key_check').fetchall() == []
