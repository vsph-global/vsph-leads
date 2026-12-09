"""Qualification consumes only explicit campaign evidence, preserving the canonical rubric."""
from urllib.parse import urlsplit

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.contact_research.contracts import ContactRequest
from vsph_leads.contact_research.service import ContactService
from vsph_leads.db import engine_for, initialize
from vsph_leads.discovery.service import DiscoveryService
from vsph_leads.discovery.source import SourceRequest
from vsph_leads.durable_run.service import DurableRunService
from vsph_leads.http_audit.campaign_fixtures import FIXTURES
from vsph_leads.http_audit.contracts import AuditRequest
from vsph_leads.http_audit.service import AuditService
from vsph_leads.qualification.contracts import EvaluateRequest
from vsph_leads.qualification.service import QualificationService


@pytest.fixture
def workspace(tmp_path):
    db = tmp_path / 'scoped-qualification.sqlite3'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        source = discovery.discover(SourceRequest(query='campaign demo', confirmed=True))
        audit = AuditService(engine, discovery)
        contacts = ContactService(engine, discovery)
        durable = DurableRunService(engine, discovery, audit)
        browser = BrowserAuditService(engine, discovery, audit, db)
        qualification = QualificationService(engine, discovery, audit, browser, durable, contacts)
        yield engine, discovery, source, audit, contacts, qualification
    finally:
        engine.dispose()


def test_immutable_contact_snapshot_survives_later_run(workspace):
    engine, _, _, _, contacts, _ = workspace
    f = FIXTURES[0]
    early = contacts.run(f.company_id, ContactRequest(request_id='early', confirmed=True, page_limit=1))
    selected = contacts.run_page(f.company_id, early.id)
    assert [item.value for item in selected.items] == ['operations manager']
    later = contacts.run(f.company_id, ContactRequest(request_id='later', confirmed=True, page_limit=8))
    assert contacts.page(f.company_id).latest.id == later.id
    assert contacts.run_page(f.company_id, early.id) == selected
    assert len(contacts.run_page(f.company_id, later.id).items) == 2
    assert contacts.run(f.company_id, ContactRequest(request_id='early', confirmed=True, page_limit=1)) == early
    with pytest.raises(IntegrityError, match='immutable'):
        with engine.begin() as conn:
            conn.execute(text("UPDATE contact_run_snapshots SET snapshot_json = '{}' WHERE run_id = :id"),
                         {'id': early.id})


def test_qualification_does_not_inherit_later_or_unselected_contacts(workspace):
    _, _, source, audit, contacts, qualification = workspace
    f = FIXTURES[0]
    http = audit.run(f.company_id, AuditRequest(request_id='audit', confirmed=True, fixture='broken'))
    early = contacts.run(f.company_id, ContactRequest(request_id='early', confirmed=True, page_limit=1))
    spec = EvaluateRequest(confirmed=True, http_audit_id=http.id)
    args = dict(campaign_source_run_id=source.run_id, campaign_contact_run_id=early.id)
    original = qualification.evaluate(f.company_id, spec, **args)
    assert original.outcome == 'qualified'
    assert original.contact_availability == 'unknown'
    assert original.contact_run_id == early.id
    later = contacts.run(f.company_id, ContactRequest(request_id='later', confirmed=True))
    assert qualification.evaluate(f.company_id, spec, **args) == original
    latest = qualification.evaluate(f.company_id, spec, campaign_source_run_id=source.run_id,
                                    campaign_contact_run_id=later.id)
    assert latest.contact_availability == 'supported_channel'
    assert latest.assessment_id != original.assessment_id
    assert latest.id == original.id
    assert all(e.parent_id == later.id for e in latest.evidence if e.kind == 'contact')
    without = qualification.evaluate(f.company_id, spec, campaign_source_run_id=source.run_id)
    assert without.contact_run_id is None
    assert without.contact_availability == 'unknown'
    assert all(e.kind != 'contact' for e in without.evidence)
    assert qualification.evaluate(f.company_id, spec).contact_availability == 'supported_channel'


def test_campaign_identity_evidence_is_limited_to_selected_source_run(workspace):
    _, discovery, source, audit, _, qualification = workspace
    f = FIXTURES[0]
    another = discovery.discover(SourceRequest(query='campaign demo', confirmed=True, city='sample north'))
    assert another.run_id != source.run_id
    http = audit.run(f.company_id, AuditRequest(request_id='audit', confirmed=True, fixture='broken'))
    result = qualification.evaluate(f.company_id, EvaluateRequest(confirmed=True, http_audit_id=http.id),
                                    campaign_source_run_id=source.run_id)
    identities = [e for e in result.evidence if e.kind == 'identity']
    assert identities and all(e.parent_id == source.run_id for e in identities)
    assert all(e.company_id == f.company_id for e in result.evidence)


def test_foreign_contact_audit_and_source_scope_rejected(workspace):
    _, discovery, source, audit, contacts, qualification = workspace
    a, b = FIXTURES[:2]
    foreign_http = audit.run(b.company_id, AuditRequest(request_id='other', confirmed=True, fixture='healthy'))
    foreign_contact = contacts.run(b.company_id, ContactRequest(request_id='other', confirmed=True, scenario='missing'))
    with pytest.raises(LookupError, match='company scope'):
        qualification.evaluate(a.company_id, EvaluateRequest(confirmed=True, http_audit_id=foreign_http.id),
                               campaign_source_run_id=source.run_id)
    with pytest.raises(LookupError, match='company scope'):
        qualification.evaluate(a.company_id, EvaluateRequest(confirmed=True),
                               campaign_source_run_id=source.run_id, campaign_contact_run_id=foreign_contact.id)
    other_source = discovery.discover(SourceRequest(query='forge', confirmed=True))
    with pytest.raises(LookupError, match='source run'):
        qualification.evaluate(a.company_id, EvaluateRequest(confirmed=True),
                               campaign_source_run_id=other_source.run_id)
    with pytest.raises(ValueError, match='source run scope'):
        qualification.evaluate(a.company_id, EvaluateRequest(confirmed=True),
                               campaign_contact_run_id=foreign_contact.id)


def test_scoped_http_audit_read_is_independent_of_bounded_history(workspace):
    _, _, source, audit, _, qualification = workspace
    f = FIXTURES[0]
    old = audit.run(f.company_id, AuditRequest(request_id='old', confirmed=True, fixture='broken'))
    for i in range(20):
        audit.run(f.company_id, AuditRequest(request_id=f'new-{i}', confirmed=True, fixture='broken'))
    assert old.id not in {item.id for item in audit.history(f.company_id, limit=20).items}
    assert audit.get_audit(f.company_id, old.id) == old
    result = qualification.evaluate(f.company_id, EvaluateRequest(confirmed=True, http_audit_id=old.id),
                                    campaign_source_run_id=source.run_id)
    assert result.outcome == 'qualified'
    assert all(e.parent_id == old.id for e in result.evidence if e.kind == 'http')
    assert all(urlsplit(e.source_url).netloc == urlsplit(f.target).netloc
               for e in result.evidence if e.kind == 'http')


def test_missing_legacy_snapshot_never_uses_current_contact_view(workspace):
    engine, _, source, _, contacts, qualification = workspace
    f = FIXTURES[0]
    run = contacts.run(f.company_id, ContactRequest(request_id='legacy', confirmed=True))
    # Simulate a pre-migration row in an isolated test database, not a real repair.
    with engine.begin() as conn:
        conn.exec_driver_sql('DROP TRIGGER contact_snapshot_no_delete')
        conn.execute(text('DELETE FROM contact_run_snapshots WHERE run_id = :id'), {'id': run.id})
    assert contacts.page(f.company_id).items
    with pytest.raises(ValueError, match='no immutable evidence snapshot'):
        qualification.evaluate(f.company_id, EvaluateRequest(confirmed=True),
                               campaign_source_run_id=source.run_id, campaign_contact_run_id=run.id)
