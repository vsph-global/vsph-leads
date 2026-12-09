"""Independent synthetic companies must never share evidence or gain live eligibility."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import pytest

from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.contracts import Seed
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.discovery.source import SourceRequest
from vsph_leads.http_audit.campaign_fixtures import FIXTURES, match_fixture
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService, eligibility
from vsph_leads.http_audit.transport import Replay, RecordedResponse, TARGET
from vsph_leads.contact_research.contracts import ContactRequest
from vsph_leads.contact_research.service import ContactService
from vsph_leads.durable_run.contracts import SaveDraftRequest
from vsph_leads.durable_run.service import DurableRunService, DraftInvalid
from vsph_leads.skill_draft.registry import DraftRequest


@pytest.fixture
def services(tmp_path):
    db = tmp_path / 'independent-fixtures.sqlite3'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        source = discovery.discover(SourceRequest(query='campaign demo', confirmed=True))
        yield engine, discovery, source, AuditService(engine, discovery), ContactService(engine, discovery)
    finally:
        engine.dispose()


def test_recorded_corpus_contains_three_eligible_companies_one_unresolved_and_one_alias(services):
    _, discovery, source, _, _ = services
    assert source.candidate_count == 5 and len(source.company_ids) == 4
    companies = [discovery.get(id_) for id_ in source.company_ids]
    eligible = [match_fixture(c) for c in companies if match_fixture(c) is not None]
    assert eligible == list(FIXTURES)
    assert len({f.company_id for f in eligible}) == 3
    assert len({f.target for f in eligible}) == 3
    assert eligibility(companies[-1]).status == 'missing_website'
    assert len(companies[0].source_details.observations) == 2


@pytest.mark.parametrize('index,expected_status,has_finding', [
    (0, 'completed', True), (1, 'completed', False), (2, 'blocked', False),
])
def test_http_recording_is_company_scoped(services, index, expected_status, has_finding):
    _, _, _, audit, _ = services
    f = FIXTURES[index]
    result = audit.run(f.company_id, AuditRequest(request_id='screen', confirmed=True, fixture=f.http_fixture))
    assert result.website_target == f.target
    assert result.status == expected_status
    assert all(o.company_id == f.company_id and urlsplit(o.source_url).netloc == urlsplit(f.target).netloc
               for o in result.observations)
    assert any(o.check_id == 'A-07' and o.status == 'finding' for o in result.observations) == has_finding
    with pytest.raises(LookupError):
        audit.get_evidence(FIXTURES[(index + 1) % 3].company_id, result.id, result.observations[0].evidence_id)


def test_contact_recordings_do_not_attribute_aster_or_other_company_channels(services):
    _, _, _, _, contacts = services
    for f in FIXTURES:
        request = ContactRequest(request_id=f.company_id, confirmed=True, scenario=f.contact_scenario)
        run = contacts.run(f.company_id, request)
        assert contacts.run(f.company_id, request) == run
        assert run.company_id == f.company_id and run.job_id == f.company_id
        page = contacts.page(f.company_id)
        assert all(urlsplit(item.source_url).netloc == urlsplit(f.target).netloc
                   for item in [*page.items, *page.unknown_items])
        if f == FIXTURES[0]:
            assert {item.value for item in page.items} == {
                'operations manager', 'enquiries@lumen-tools.example.test'}
        else:
            assert page.items == []
            assert page.unknown_items


def test_same_domain_operator_seed_does_not_grant_eligibility(services):
    _, discovery, _, audit, contacts = services
    f = FIXTURES[0]
    seed = discovery.import_seed(Seed(business_name=f.name, website_url=f.target, city=f.city)).business
    assert seed.id != f.company_id
    assert eligibility(seed).status == 'candidate_unverified'
    with pytest.raises(ValueError):
        audit.run(seed.id, AuditRequest(request_id='denied', confirmed=True, fixture='broken'))
    with pytest.raises(ValueError):
        contacts.run(seed.id, ContactRequest(request_id='denied', confirmed=True))


def test_unavailable_recordings_and_cross_origin_redirect_are_denied(services):
    engine, discovery, _, audit, contacts = services
    f = FIXTURES[0]
    with pytest.raises(ValueError):
        audit.run(f.company_id, AuditRequest(request_id='wrong', confirmed=True, fixture='healthy'))
    with pytest.raises(ValueError):
        contacts.run(f.company_id, ContactRequest(request_id='wrong', confirmed=True, scenario='missing'))
    durable = DurableRunService(engine, discovery, audit)
    with pytest.raises(DraftInvalid):
        durable.save_draft(SaveDraftRequest(draft=DraftRequest(
            schema_version=1, skill_id='website_audit', skill_version=1,
            inputs={'company_id': f.company_id}), fixture='healthy'))
    replay = Replay({f.target: RecordedResponse(code=302, location=TARGET),
                     TARGET: RecordedResponse(body='other company')}, target=f.target)
    assert replay.fetch(f.target).status == 'blocked'
    assert replay.requests == 1
    assert replay.fetch(TARGET).status == 'blocked'
    assert replay.requests == 1
    with pytest.raises(ValueError):
        Replay({}, target='https://arbitrary.example.test/')


def test_cross_company_contact_job_id_collision_is_rejected_without_mutation(services):
    _, _, _, _, contacts = services
    a, b = FIXTURES[:2]
    first_request = ContactRequest(request_id='shared-job', confirmed=True, scenario=a.contact_scenario)
    first = contacts.run(a.company_id, first_request)
    original = contacts.page(a.company_id)
    with pytest.raises(ValueError, match='different company'):
        contacts.run(b.company_id, ContactRequest(
            request_id='shared-job', confirmed=True, scenario=b.contact_scenario))
    assert contacts.page(a.company_id) == original
    assert contacts.page(b.company_id).latest is None
    assert contacts.run(a.company_id, first_request) == first


def test_concurrent_cross_company_contact_job_id_collision_is_safe(services):
    _, _, _, _, contacts = services
    def run(fixture):
        try:
            return contacts.run(fixture.company_id, ContactRequest(
                request_id='concurrent-job', confirmed=True, scenario=fixture.contact_scenario))
        except ValueError as error:
            assert 'different company' in str(error)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, FIXTURES[:2]))
    winners = [result for result in results if result is not None]
    assert len(winners) == 1
    for fixture in FIXTURES[:2]:
        page = contacts.page(fixture.company_id)
        if fixture.company_id == winners[0].company_id:
            assert page.latest == winners[0]
        else:
            assert page.latest is None and page.items == [] and page.unknown_items == []
