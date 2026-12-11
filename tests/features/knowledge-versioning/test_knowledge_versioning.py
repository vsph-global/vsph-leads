"""TCT-020 knowledge versioning: propose, approve, preview, immutable history."""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from vsph_leads.app import create_app
from vsph_leads.db import REVISION, initialize

BASE = 'http://127.0.0.1:8765'
ASTER = json.loads((Path(__file__).resolve().parents[2] / 'contracts/seed.json').read_text())
ASTER_ID = '8cfa50e0-19b8-518d-90f4-930801a7d103'
OPERATOR = 'ops-local'
KIND_SERVICE = 'service_catalog'
KIND_QUALIFICATION = 'qualification_rules'
KIND_EXCLUSION = 'exclusion_rules'
KIND_TARGETING = 'targeting_rules'


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def seed(tmp_path):
    db = tmp_path / 'knowledge-versioning.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.post('/api/companies/import', json=ASTER, headers=headers(client)).status_code == 200
    return db


def insert_assessment(db, company_id=ASTER_ID):
    with sqlite3.connect(db) as connection:
        connection.execute(
            'INSERT INTO opportunity_assessments'
            '(id, opportunity_id, company_id, evaluated_at, lower_bp, confidence_order,'
            ' evidence_recency, outcome, snapshot_json)'
            'VALUES (?,?,?,?,?,?,?,?,?)',
            (str(uuid4()), str(uuid4()), company_id, '2026-12-08T00:00:00+00:00', 7000, 0,
             '2026-12-08T00:00:00+00:00', 'qualified', '{}'))
        connection.commit()


def test_revision_and_migration(tmp_path):
    db = tmp_path / 'knowledge-migration.sqlite3'
    initialize(db)
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT version_num FROM alembic_version').fetchone() == (REVISION,)
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='knowledge_versions'"
        ).fetchone() is not None


def test_propose_and_list_versions(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        proposed = client.post(f'/api/knowledge/{KIND_SERVICE}', json={
            'kind': KIND_SERVICE,
            'content': {'services': [{'id': 'web-modernization', 'name': 'Website modernization'}]},
            'content_schema': 'service-catalog-v1',
            'operator': OPERATOR,
        }, headers=headers(client))
        assert proposed.status_code == 201, proposed.text
        body = proposed.json()
        assert body['kind'] == KIND_SERVICE
        assert body['version'] == 1
        assert body['approval_status'] == 'pending'
        assert body['operator'] == OPERATOR
        assert body['digest']
        page = client.get(f'/api/knowledge/{KIND_SERVICE}', headers=headers(client)).json()
        assert page['total'] == 1
        assert page['items'][0]['id'] == body['id']


def test_approve_supersedes_previous(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        v1 = client.post(f'/api/knowledge/{KIND_QUALIFICATION}', json={
            'kind': KIND_QUALIFICATION,
            'content': {'rubric_version': 'qualification-fixture-v1', 'weights': {'improvement_need': 30, 'service_fit': 30, 'commercial_potential': 20, 'contact_availability': 10, 'evidence_quality': 10}},
            'content_schema': 'qualification-rules-v1',
            'operator': OPERATOR,
        }, headers=headers(client)).json()
        assert v1['version'] == 1
        approved_v1 = client.post(f'/api/knowledge/{KIND_QUALIFICATION}/1/approve', json={
            'operator': OPERATOR, 'reason': 'Initial approved rubric.',
        }, headers=headers(client)).json()
        assert approved_v1['approval_status'] == 'approved'
        assert approved_v1['approved_at'] is not None

        v2 = client.post(f'/api/knowledge/{KIND_QUALIFICATION}', json={
            'kind': KIND_QUALIFICATION,
            'content': {'rubric_version': 'qualification-fixture-v2', 'weights': {'improvement_need': 40, 'service_fit': 20, 'commercial_potential': 20, 'contact_availability': 10, 'evidence_quality': 10}},
            'content_schema': 'qualification-rules-v1',
            'operator': OPERATOR,
        }, headers=headers(client)).json()
        assert v2['version'] == 2
        assert v2['approval_status'] == 'pending'
        assert v2['digest'] != v1['digest']

        approved_v2 = client.post(f'/api/knowledge/{KIND_QUALIFICATION}/2/approve', json={
            'operator': OPERATOR, 'reason': 'Calibrated improvement weight.',
        }, headers=headers(client)).json()
        assert approved_v2['approval_status'] == 'approved'

        page = client.get(f'/api/knowledge/{KIND_QUALIFICATION}', headers=headers(client)).json()
        statuses = {item['version']: item['approval_status'] for item in page['items']}
        assert statuses == {1: 'superseded', 2: 'approved'}


def test_get_version_and_unknown_404(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.get(f'/api/knowledge/{KIND_EXCLUSION}/99', headers=headers(client)).status_code == 404
        assert client.get(f'/api/knowledge/{KIND_EXCLUSION}', headers=headers(client)).json()['total'] == 0


def test_invalid_content_rejected(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        response = client.post(f'/api/knowledge/{KIND_QUALIFICATION}', json={
            'kind': KIND_QUALIFICATION,
            'content': {'rubric_version': 'x', 'weights': {'improvement_need': 200}},
            'content_schema': 'qualification-rules-v1',
            'operator': OPERATOR,
        }, headers=headers(client))
        assert response.status_code == 409, response.text


def test_preview_effect(tmp_path):
    db = seed(tmp_path)
    insert_assessment(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        preview = client.get(f'/api/knowledge/{KIND_QUALIFICATION}/preview',
                             headers=headers(client)).json()
        assert preview['kind'] == KIND_QUALIFICATION
        assert preview['recompute_required'] is True
        assert 'opportunity' in preview['affected_scope'].lower()
        service_preview = client.get(f'/api/knowledge/{KIND_SERVICE}/preview',
                                     headers=headers(client)).json()
        assert service_preview['kind'] == KIND_SERVICE
        assert service_preview['recompute_required'] is False


def test_persist_across_restart(tmp_path):
    db = seed(tmp_path)
    with TestClient(create_app(db), base_url=BASE) as client:
        client.post(f'/api/knowledge/{KIND_TARGETING}', json={
            'kind': KIND_TARGETING,
            'content': {'sectors': ['manufacturing']},
            'content_schema': 'targeting-rules-v1',
            'operator': OPERATOR,
        }, headers=headers(client))
    # Re-initialize the same database file; versions must survive.
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        page = client.get(f'/api/knowledge/{KIND_TARGETING}', headers=headers(client)).json()
        assert page['total'] == 1
        assert page['items'][0]['approval_status'] == 'pending'
