"""TCT-017 review collections: idempotent save/unsave, approve/reject/defer, queue."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import REVISION, initialize
from vsph_leads.review_collections.contracts import ReviewDisposition

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'
OPPORTUNITY_ID = str(uuid5(NAMESPACE_URL, 'vsph:qualification:' + ASTER_ID + ':website-modernization'))


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def seed(tmp_path):
    db = tmp_path / 'review-collections.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post('/api/companies/import', json=ASTER, headers=headers(client)).status_code == 200
    return db


def insert_assessment(db, company_id=ASTER_ID, opportunity_id=OPPORTUNITY_ID,
                      outcome='qualified'):
    with sqlite3.connect(db) as connection:
        connection.execute(
            'INSERT INTO opportunity_assessments'
            '(id, opportunity_id, company_id, evaluated_at, lower_bp, confidence_order,'
            ' evidence_recency, outcome, snapshot_json)'
            'VALUES (?,?,?,?,?,?,?,?,?)',
            (str(uuid4()), opportunity_id, company_id, '2026-12-08T00:00:00+00:00', 7000, 0,
             '2026-12-08T00:00:00+00:00', outcome, '{}'))
        connection.commit()


def test_revision_migrated(tmp_path):
    db = tmp_path / 'review-migration.sqlite3'
    initialize(db)
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT version_num FROM alembic_version').fetchone() == (REVISION,)
        assert connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='opportunity_reviews'").fetchone() is not None


def test_save_and_current_review(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        saved = client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                            json={'disposition': 'approved', 'reason': 'Supported navigation finding.',
                                  'operator': 'ops-local'},
                            headers=headers(client))
        assert saved.status_code == 201, saved.text
        body = saved.json()
        assert body['disposition'] == 'approved'
        assert body['reason'] == 'Supported navigation finding.'
        assert body['operator'] == 'ops-local'
        assert body['opportunity_id'] == OPPORTUNITY_ID
        assert body['company_id'] == ASTER_ID
        current = client.get(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                             headers=headers(client))
        assert current.status_code == 200
        assert current.json()['id'] == body['id']


def test_save_review_is_idempotent(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        first = client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                            json={'disposition': 'saved', 'operator': 'ops-local'},
                            headers=headers(client)).json()
        again = client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                            json={'disposition': 'saved', 'operator': 'ops-local'},
                            headers=headers(client)).json()
        assert again['id'] == first['id']
        queue = client.get(f'/api/companies/{ASTER_ID}/reviews', headers=headers(client)).json()
        assert queue['total'] == 1


def test_different_disposition_appends_history(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                    json={'disposition': 'saved', 'operator': 'ops-local'}, headers=headers(client))
        second = client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                             json={'disposition': 'approved', 'reason': 'Clear service fit.',
                                   'operator': 'ops-local'}, headers=headers(client)).json()
        assert second['disposition'] == 'approved'
        assert first_id(client, ASTER_ID, OPPORTUNITY_ID) == second['id']
        queue = client.get(f'/api/companies/{ASTER_ID}/reviews', headers=headers(client)).json()
        assert queue['total'] == 2
        assert queue['items'][0]['disposition'] == 'approved'


def test_reason_required_for_decisive_disposition(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        for disposition in ('approved', 'rejected', 'deferred'):
            response = client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                                   json={'disposition': disposition, 'operator': 'ops-local'},
                                   headers=headers(client))
            assert response.status_code == 409, disposition


def test_unknown_company_or_opportunity_is_404(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post(f'/api/companies/missing/opportunities/{OPPORTUNITY_ID}/review',
                           json={'disposition': 'saved', 'operator': 'ops-local'},
                           headers=headers(client)).status_code == 404
        assert client.post(f'/api/companies/{ASTER_ID}/opportunities/missing/review',
                           json={'disposition': 'saved', 'operator': 'ops-local'},
                           headers=headers(client)).status_code == 404
        assert client.get(f'/api/companies/missing/reviews', headers=headers(client)).status_code == 404
        assert client.get(f'/api/companies/{ASTER_ID}/opportunities/missing/review',
                          headers=headers(client)).status_code == 404


def test_unsave_and_queue_ordering(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                    json={'disposition': 'saved', 'operator': 'ops-local'},
                    headers=headers(client))
        client.post(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                    json={'disposition': 'unsaved', 'operator': 'ops-local'},
                    headers=headers(client))
        current = client.get(f'/api/companies/{ASTER_ID}/opportunities/{OPPORTUNITY_ID}/review',
                             headers=headers(client)).json()
        assert current['disposition'] == 'unsaved'
        queue = client.get(f'/api/companies/{ASTER_ID}/reviews', headers=headers(client)).json()
        assert queue['total'] == 2
        assert [item['disposition'] for item in queue['items']] == ['unsaved', 'saved']


def first_id(client, company_id, opportunity_id):
    return client.get(f'/api/companies/{company_id}/opportunities/{opportunity_id}/review',
                      headers=headers(client)).json()['id']
