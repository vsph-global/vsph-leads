"""TCT-012: stored facet search and comparison stay read-only and honest about unknowns."""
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
MISSING = '00000000-0000-0000-0000-000000000000'
SEEDS = [
    ASTER,
    {'business_name': 'Bracket Works (fictional)', 'website_url': 'https://bracket.example.test/',
     'industry': 'Manufacturing', 'city': 'Sample City', 'region': 'North', 'country': 'Fictionland'},
    {'business_name': 'Crate Logistics (fictional)', 'industry': 'Logistics', 'city': 'Other City',
     'region': 'South', 'country': 'Elsewhere'},
    {'business_name': 'Bracket Works (fictional)', 'website_url': 'https://bracket.example.test/two',
     'industry': 'Manufacturing', 'city': 'Other City', 'region': 'South', 'country': 'Elsewhere'},
]


def headers(client):
    return {'Origin': BASE, 'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}


def audit(client, company_id=ASTER_ID, request_id='compare-audit'):
    response = client.post(f'/api/companies/{company_id}/audits',
                           json={'request_id': request_id, 'confirmed': True}, headers=headers(client))
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def seeded(tmp_path):
    db = tmp_path / 'search-compare.sqlite3'
    initialize(db)
    with TestClient(create_app(db), base_url=BASE) as client:
        businesses = [client.post('/api/companies/import', json=seed, headers=headers(client)).json()['business']
                      for seed in SEEDS]
    return db, businesses


def test_filters_sort_facets_and_stable_pagination(seeded):
    db, _ = seeded
    with TestClient(create_app(db), base_url=BASE) as client:
        page = client.get('/api/search').json()
        assert page['total'] == 4 and page['limit'] == 25 and page['offset'] == 0
        assert page['scope'] == {'q': '', 'industry': None, 'city': None, 'region': None,
                                 'country': None, 'website': None, 'sort': 'name'}
        assert [item['business_name'] for item in page['items']] == [
            'Aster Forge (fictional)', 'Bracket Works (fictional)', 'Bracket Works (fictional)',
            'Crate Logistics (fictional)']
        assert page['as_of'].endswith('Z') or page['as_of'].endswith('+00:00')
        assert page['items'][0]['website_status'] == 'candidate_unverified'
        assert page['items'][0]['website_resolution'] == 'candidate_unverified'
        assert page['items'][0]['identity_resolution'] == 'unresolved'
        assert page['items'][0]['source_observation_count'] == 0
        assert page['items'][0]['evidence_count'] == 1
        assert page['items'][0]['attributions'] == ['Synthetic operator fixture']
        assert page['items'][0]['source_attributions'] == []
        assert page['items'][0]['latest_audit'] is None

        full = [item['id'] for item in page['items']]
        paged = client.get('/api/search', params={'limit': 2, 'offset': 2}).json()
        assert [item['id'] for item in paged['items']] == full[2:]

        manufacturing = client.get('/api/search', params={'industry': 'Manufacturing'}).json()
        assert manufacturing['total'] == 2
        assert {item['industry'] for item in manufacturing['items']} == {'Manufacturing'}
        assert manufacturing['items'][0]['city'] != manufacturing['items'][1]['city']

        sample_city = client.get('/api/search', params={'city': 'Sample City'}).json()
        assert sample_city['total'] == 2
        assert client.get('/api/search', params={'q': 'aster'}).json()['total'] == 1
        no_website = client.get('/api/search', params={'website': 'not_discovered'}).json()
        assert no_website['total'] == 1 and no_website['items'][0]['website_status'] == 'not_discovered'

        by_city = client.get('/api/search', params={'sort': 'city'}).json()
        assert [item['city'] for item in by_city['items']] == ['Other City', 'Other City', 'Sample City', 'Sample City']
        assert by_city['scope']['sort'] == 'city'

        empty = client.get('/api/search', params={'industry': 'Banking'}).json()
        assert empty['total'] == 0 and empty['items'] == []
        facets = {facet['value']: facet['count'] for facet in empty['facets']['industries']}
        assert facets == {'Logistics': 1, 'Manufacturing': 2}

        for params in ({'limit': 0}, {'offset': -1}, {'limit': 101}, {'sort': 'evil'},
                       {'website': 'verified'}, {'q': 'x' * 201}):
            assert client.get('/api/search', params=params).status_code == 422, params


def test_compare_keeps_missing_and_unaudited_data_unknown(seeded):
    db, businesses = seeded
    target = next(item for item in businesses if item['business_name'].startswith('Crate'))
    with TestClient(create_app(db), base_url=BASE) as client:
        stored_audit = audit(client)
        first = client.get('/api/search/compare',
                           params={'ids': f"{ASTER_ID},{target['id']}"}).json()
        assert first['as_of'].endswith('Z') or first['as_of'].endswith('+00:00')
        assert [item['id'] for item in first['items']] == [ASTER_ID, target['id']]
        audited, unaudited = first['items']
        assert audited['latest_audit']['id'] == stored_audit['id']
        assert audited['latest_audit']['status'] == 'completed'
        assert audited['latest_audit']['intended_checks'] == 14
        assert audited['latest_audit']['measured_checks'] > 0
        assert audited['eligibility']['status'] == 'supported_fixture'
        assert unaudited['latest_audit'] is None
        assert unaudited['eligibility']['status'] == 'missing_website'
        assert unaudited['website_status'] == 'not_discovered'

        missing = client.get('/api/search/compare', params={'ids': f"{ASTER_ID},{MISSING}"}).json()
        assert [item['id'] for item in missing['items']] == [ASTER_ID]
        assert missing['missing'] == [MISSING]

        deduped = client.get('/api/search/compare',
                             params={'ids': f"{ASTER_ID},{ASTER_ID},{target['id']}"}).json()
        assert [item['id'] for item in deduped['items']] == [ASTER_ID, target['id']]

        for ids in (ASTER_ID, '', f"{ASTER_ID},bad id", ','.join([ASTER_ID] * 6), 'x' * 81):
            assert client.get('/api/search/compare', params={'ids': ids}).status_code == 422, ids


def test_summary_preserves_recorded_ambiguity(seeded):
    db, _ = seeded
    with TestClient(create_app(db), base_url=BASE) as client:
        body = {'source_id': 'synthetic_directory_v1', 'query': 'forge', 'confirmed': True}
        assert client.post('/api/companies/discover', json=body, headers=headers(client)).status_code == 200
        assert client.post('/api/companies/discover', json={**body, 'query': 'forge refresh'},
                           headers=headers(client)).status_code == 200
        page = client.get('/api/search', params={'q': 'forge'}).json()
        ambiguous = [item for item in page['items'] if item['website_resolution'] == 'ambiguous']
        assert ambiguous
        assert all(item['identity_resolution'] == 'ambiguous' for item in ambiguous)
        assert all(item['source_observation_count'] > 2 for item in ambiguous)
        assert all(item['source_attributions'] for item in ambiguous)


def test_reads_do_not_write_and_survive_restart(seeded):
    db, businesses = seeded
    ids = f"{ASTER_ID},{businesses[-1]['id']}"

    def counts():
        with sqlite3.connect(db) as connection:
            return tuple(connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                         for table in ('companies', 'seed_evidence', 'http_audits', 'http_audit_evidence'))

    with TestClient(create_app(db), base_url=BASE) as client:
        audit(client)
        before = counts()
        assert client.get('/api/search', params={'industry': 'Manufacturing'}).status_code == 200
        assert client.get('/api/search/compare', params={'ids': ids}).status_code == 200
        assert counts() == before

    with TestClient(create_app(db), base_url=BASE) as restarted:
        page = restarted.get('/api/search').json()
        assert page['total'] == 4
        compared = restarted.get('/api/search/compare', params={'ids': ids}).json()
        assert compared['items'][0]['latest_audit']['status'] == 'completed'
