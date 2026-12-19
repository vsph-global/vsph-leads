"""TCT-015 public seams over actual synthetic audit, contact and SQLite storage."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from vsph_leads.app import create_app
from vsph_leads.browser_audit.artifacts import Artifacts
from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.contact_research.contracts import ContactRequest
from vsph_leads.contact_research.service import ContactService
from vsph_leads.db import ROOT, engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.durable_run.service import DurableRunService
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService, FIXTURE_COMPANY
from vsph_leads.qualification.contracts import EvaluateRequest
from vsph_leads.qualification.service import QualificationService

BASE = 'http://127.0.0.1:8765'
SEED = json.loads((ROOT / 'tests/contracts/seed.json').read_text())
PATH = '/api/companies/' + FIXTURE_COMPANY


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def post(client, path, body):
    r = client.post(path, json=body, headers=headers(client))
    assert r.status_code == 200, r.text
    return r.json()


def seed(client):
    company = post(client, '/api/companies/import', SEED)['business']
    assert company['id'] == FIXTURE_COMPANY
    assert company['identity_status'] == 'unresolved'


def audit(client, fixture):
    return post(client, PATH + '/audits', {'confirmed': True, 'request_id': fixture, 'fixture': fixture})


def browser(client, source, fixture):
    return post(client, PATH + '/browser-audits', {
        'confirmed': True, 'request_id': 'browser-' + fixture, 'fixture': fixture,
        'http_audit_id': source['id'],
        'http_evidence_id': next(o['evidence_id'] for o in source['observations'] if o['check_id'] == 'A-01'),
    })


def evaluate(client, source=None, capture=None, path=PATH):
    body = {'confirmed': True, 'http_audit_id': source['id'] if source else None,
            'browser_audit_id': capture['id'] if capture else None}
    return post(client, path + '/opportunities', body)


def test_scoped_ranking_idempotent_unknown_and_restart(tmp_path, monkeypatch):
    db = tmp_path / 'qualification.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        seed(client)
        endpoint = PATH + '/opportunities'
        assert client.post(endpoint, json={'confirmed': True}).status_code == 403
        assert client.post(endpoint, json={'confirmed': False}, headers=headers(client)).status_code == 409
        assert client.post(endpoint, json={'confirmed': True, 'score': 100}, headers=headers(client)).status_code == 422
        assert client.get('/api/opportunities').json()['total'] == 0
        broken = audit(client, 'broken')
        qualified = evaluate(client, broken)
        assert qualified['outcome'] == 'qualified'
        assert qualified['scope'] == 'synthetic_only'
        assert qualified['review_state'] == 'pending'
        assert qualified['sales_intent'] == 'inferred_need'
        assert qualified['contact_availability'] == 'unknown'
        assert (qualified['lower'], qualified['upper'], qualified['coverage']) == (51, 81, 70)
        assert qualified['priority'] == 'review'
        assert {f['name'] for f in qualified['factors'] if f['value'] is None} == {
            'commercial_potential', 'contact_availability'}
        assert any(e['check_id'] == 'A-07' and e['status'] == 'finding' for e in qualified['evidence'])
        assert evaluate(client, broken) == qualified
        other = post(client, '/api/companies/import', {'business_name': 'Unresolved fictional company', 'industry': 'Manufacturing', 'city': 'Other City'})['business']
        other_path = '/api/companies/' + other['id']
        unresolved = evaluate(client, path=other_path)
        assert unresolved['outcome'] == 'inconclusive'
        assert next(g for g in unresolved['gates'] if g['gate'] == 'identity')['status'] == 'unknown'
        assert client.post(other_path + '/opportunities', json={'confirmed': True, 'http_audit_id': broken['id']},
                           headers=headers(client)).status_code == 404
        results = client.get('/api/opportunities', params={'limit': 1}).json()
        assert results['total'] == 2 and results['items'] == [qualified]
        assert client.get('/api/opportunities', params={'limit': 1, 'offset': 1}).json()['items'] == [unresolved]
        scoped = client.get('/api/opportunities', params={'q': 'UNRESOLVED', 'limit': 1}).json()
        assert scoped['total'] == 1 and scoped['items'] == [unresolved]
        assert scoped['company_industries'] == {other['id']: 'Manufacturing'}
        assert client.get('/api/opportunities', params={'industry': 'manufacturing', 'city': 'Other City', 'website': 'not_discovered'}).json()['items'] == [unresolved]
        assert client.get('/api/opportunities', params={'q': '%'}).json()['total'] == 0
        assert client.get('/api/opportunities', params={'q': 'x'*201}).status_code == 422
        assert client.get('/api/opportunities', params={'q': 'Unresolved', 'outcome': 'qualified'}).json()['total'] == 0
        blocked = audit(client, 'blocked')
        inconclusive = evaluate(client, blocked)
        assert inconclusive['outcome'] == 'inconclusive'
        assert inconclusive['id'] == qualified['id'] and inconclusive['assessment_id'] != qualified['assessment_id']
        assert any(e['status'] == 'blocked' for e in inconclusive['evidence'])
        assert not any(e['status'] == 'finding' for e in inconclusive['evidence'])
        detail = '/api/opportunities/' + qualified['id']
        assert client.get(detail).json() == inconclusive
        history = client.get(detail + '/assessments').json()
        assert history['items'] == [inconclusive, qualified]
        assert evaluate(client, broken) == qualified
        assert client.get(detail).json() == inconclusive
        assert client.get('/api/opportunities', params={'outcome': 'qualified'}).json()['total'] == 0
        assert client.get('/api/opportunities', params={'limit': 101}).status_code == 422
        assert client.get(PATH + '/audits').json()['total'] == 2
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Stored opportunity retrieval must not execute research')
    monkeypatch.setattr(AuditService, 'history', forbidden)
    monkeypatch.setattr(ContactService, 'page', forbidden)
    with TestClient(create_app(db), base_url=BASE) as client:
        assert client.get(detail).json() == inconclusive
        assert client.get(detail + '/assessments').json()['total'] == 2


def test_browser_healthy_rejected_overflow_qualified_and_missing_artifact(tmp_path):
    db = tmp_path / 'qualification-browser.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        seed(client)
        healthy = audit(client, 'healthy')
        capture = browser(client, healthy, 'healthy')
        rejected = evaluate(client, healthy, capture)
        assert rejected['outcome'] == 'rejected'
        assert rejected['priority'] == 'rejected'
        overflow = browser(client, healthy, 'overflow')
        qualified = evaluate(client, healthy, overflow)
        assert qualified['outcome'] == 'qualified'
        assert any(e['kind'] == 'browser' and e['check_id'] == 'A-06' and e['status'] == 'finding'
                   for e in qualified['evidence'])
        path = Artifacts(db).path(overflow['captures'][0]['artifact']['id'])
        path.write_bytes(b'corrupt fixture artifact')
        missing = evaluate(client, healthy, overflow)
        assert missing['outcome'] == 'inconclusive'
        assert next(g for g in missing['gates'] if g['gate'] == 'evidence')['status'] == 'unknown'


def test_migration_contacts_transaction_concurrency_and_backup(tmp_path):
    db = tmp_path / 'qualification-upgrade.sqlite3'
    engine = engine_for(db)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            cfg = Config(str(ROOT / 'alembic.ini'))
            cfg.set_main_option('script_location', str(ROOT / 'migrations').replace('%', '%%'))
            cfg.attributes['connection'] = conn
            command.upgrade(cfg, '0006_contact_research')
            conn.commit()
        discovery = DiscoveryService(engine)
        company = discovery.import_seed(Seed.model_validate(SEED)).business
        http = AuditService(engine, discovery)
        source = http.run(company.id, AuditRequest(request_id='migration', confirmed=True, fixture='broken'))
        # Seed the historical schema using an explicit synthetic fixture, not
        # today's ContactService (which requires the later snapshot migration).
        from uuid import NAMESPACE_URL, uuid5
        from vsph_leads.contact_research.extract import ROLES, extract
        from vsph_leads.contact_research.fixtures import STAMP, document
        request = ContactRequest(request_id='qualification-contact', confirmed=True, scenario='positive')
        run_id = str(uuid5(NAMESPACE_URL, f'vsph:contact-run:v1:{company.id}:{request.request_id}'))
        recorded = document(request.scenario, request.page_limit)
        supported = extract(recorded)['contacts']
        assert supported and all(item['status'] == 'supported' for item in supported)
        with engine.begin() as conn:
            conn.exec_driver_sql("""
                INSERT INTO contact_runs (id,company_id,job_id,scenario,request_json,status,
                    pages_used,supported_count,unknown_count,captured_at,limitations_json,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (run_id, company.id, request.request_id, request.scenario, request.model_dump_json(),
                  'completed', len(recorded['pages']), len(supported), 0, STAMP,
                  json.dumps(['Synthetic legacy test fixture']), STAMP))
            for item in supported:
                kind = 'channel' if 'channel' in item else 'role'
                value = item[kind]
                contact_id = str(uuid5(NAMESPACE_URL, f'vsph:contact:v1:{company.id}:{kind}:{value.casefold()}'))
                conn.exec_driver_sql("""
                    INSERT INTO contacts (id,company_id,run_id,kind,value,normalized_value,role_rank,
                        source_url,attribution,captured_at,excerpt,relevance_reason,limitations_json,
                        first_observed_at,last_observed_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (contact_id, company.id, run_id, kind, value, value.casefold(),
                      ROLES.get(value.casefold(), 5), item['source_url'], 'Synthetic contact fixture',
                      item['captured_at'], item['excerpt'], item['relevance_reason'],
                      json.dumps(item['limitations']), item['captured_at'], item['captured_at']))
        legacy = ContactService(engine, discovery).page(company.id)
        assert legacy.latest.id == run_id and len(legacy.items) == len(supported)
    finally:
        engine.dispose()
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        assert discovery.get(company.id) == company
        http = AuditService(engine, discovery)
        assert http.history(company.id).items == [source]
        migrated_contacts = ContactService(engine, discovery)
        assert migrated_contacts.page(company.id) == legacy
        with pytest.raises(ValueError, match='no immutable evidence snapshot'):
            migrated_contacts.run_page(company.id, run_id)
        svc = QualificationService(engine, discovery, http, BrowserAuditService(engine, discovery, http, db),
                                   DurableRunService(engine, discovery, http), ContactService(engine, discovery))
        spec = EvaluateRequest(confirmed=True, http_audit_id=source.id)
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE TRIGGER reject_qualification BEFORE INSERT ON opportunity_assessments BEGIN SELECT RAISE(ABORT, 'fixture rollback'); END")
        with pytest.raises(IntegrityError, match='fixture rollback'):
            svc.evaluate(company.id, spec)
        assert svc.page().total == 0
        with engine.begin() as conn:
            conn.exec_driver_sql('DROP TRIGGER reject_qualification')
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = list(pool.map(lambda _: svc.evaluate(company.id, spec), range(2)))
        assert a == b and a.outcome == 'qualified'
        assert a.contact_availability == 'supported_channel'
        assert a.sales_intent == 'inferred_need'
        assert next(f for f in a.factors if f.name == 'commercial_potential').value is None
        assert svc.page(opportunity_id=a.id, history=True).total == 1
    finally:
        engine.dispose()
    backup = tmp_path / 'qualification-backup.sqlite3'
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst:
        src.backup(dst)
    initialize(backup)
    with TestClient(create_app(backup), base_url=BASE) as client:
        assert client.get('/api/opportunities/' + a.id).json() == a.model_dump(mode='json')
    with closing(sqlite3.connect(backup)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert conn.execute('PRAGMA foreign_key_check').fetchall() == []


def test_missing_authoritative_evidence_is_inconclusive(tmp_path, monkeypatch):
    db = tmp_path / 'qualification-missing.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        seed(client)
        broken = audit(client, 'broken')
        missing_id = next(o['evidence_id'] for o in broken['observations'] if o['check_id'] == 'A-07' and o['status'] == 'finding')
        original = AuditService.get_evidence

        def missing(self, company_id, audit_id, evidence_id):
            if evidence_id == missing_id:
                raise LookupError('Missing synthetic evidence')
            return original(self, company_id, audit_id, evidence_id)

        monkeypatch.setattr(AuditService, 'get_evidence', missing)
        result = evaluate(client, broken)
        assert result['outcome'] == 'inconclusive'
        assert result['sales_intent'] == 'unknown'
        assert next(g for g in result['gates'] if g['gate'] == 'evidence')['status'] == 'unknown'
