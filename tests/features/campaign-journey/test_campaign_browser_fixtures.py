"""Browser captures retain company-specific offline provenance and artifacts."""
from urllib.parse import urlsplit

import pytest
from pydantic import ValidationError

from vsph_leads.browser_audit.capture import ASTER, CEDAR, LUMEN, fixture_allowed, markup
from vsph_leads.browser_audit.contracts import BrowserAuditRead, BrowserRequest
from vsph_leads.browser_audit.service import BrowserAuditService
from vsph_leads.browser_audit.worker import _command, capture_bounded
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
    db = tmp_path / 'browser-campaign.sqlite3'
    initialize(db)
    engine = engine_for(db)
    try:
        discovery = DiscoveryService(engine)
        source = discovery.discover(SourceRequest(query='campaign demo', confirmed=True))
        audit = AuditService(engine, discovery)
        browser = BrowserAuditService(engine, discovery, audit, db)
        qualification = QualificationService(engine, discovery, audit, browser,
            DurableRunService(engine, discovery, audit), ContactService(engine, discovery))
        yield source, audit, browser, qualification
    finally:
        engine.dispose()


def test_browser_fixture_allowlist_and_documents():
    assert fixture_allowed('broken', LUMEN)
    assert fixture_allowed('healthy', CEDAR)
    assert not fixture_allowed('healthy', LUMEN)
    assert not fixture_allowed('broken', CEDAR)
    assert not fixture_allowed('healthy', 'https://sable-components.example.test/')
    assert not fixture_allowed('healthy', 'https://external.invalid/')
    assert 'Lumen Tools' in markup('broken', '/', LUMEN)
    assert 'Aster Forge' not in markup('broken', '/', LUMEN)
    assert 'Cedar Instruments' in markup('healthy', '/', CEDAR)
    assert '/about' in markup('healthy', '/', CEDAR)
    assert 'Aster Forge' in markup('healthy', '/', ASTER)
    assert _command('broken', LUMEN)[-2:] == ['broken', 'lumen']
    assert _command('healthy', CEDAR)[-2:] == ['healthy', 'cedar']
    with pytest.raises(ValueError):
        capture_bounded('healthy', 'https://external.invalid/')
    with pytest.raises(ValueError):
        markup('healthy', '/services', CEDAR)


def request_for(audit, fixture, key='browser'):
    return BrowserRequest(request_id=key, confirmed=True, fixture=fixture,
        http_audit_id=audit.id,
        http_evidence_id=next(o.evidence_id for o in audit.observations if o.check_id == 'A-01'))


@pytest.mark.parametrize('index, expected_status, expected_outcome', [
    (0, 'completed', 'qualified'),
    (1, 'completed', 'rejected'),
])
def test_real_company_scoped_browser_capture_and_qualification(workspace, index, expected_status, expected_outcome):
    source, audit, browser, qualification = workspace
    fixture = FIXTURES[index]
    http = audit.run(fixture.company_id, AuditRequest(request_id='http', confirmed=True,
                                                     fixture=fixture.http_fixture))
    spec = request_for(http, fixture.http_fixture)
    captured = browser.run(fixture.company_id, spec)
    assert captured.status == expected_status, captured.limitations
    assert captured.website_target == fixture.target
    assert {c.measurement.viewport for c in captured.captures} == {'desktop', 'mobile'}
    for capture in captured.captures:
        assert capture.measurement.source_url == fixture.target
        assert all(urlsplit(n.url).netloc == urlsplit(fixture.target).netloc
                   for n in capture.measurement.sampled_navigation)
        assert all(o.source_url == fixture.target and o.company_id == fixture.company_id
                   for o in capture.observations)
        assert browser.get_artifact(fixture.company_id, captured.id, capture.artifact.id).startswith(b'\x89PNG')
        nav = next(o for o in capture.observations if o.check_id == 'A-07')
        assert nav.status == ('finding' if index == 0 else 'pass')
    assert browser.run(fixture.company_id, spec) == captured
    tampered = captured.model_dump(mode='json')
    tampered['captures'][0]['observations'][0]['source_url'] = ASTER
    with pytest.raises(ValidationError, match='scope mismatch'):
        BrowserAuditRead.model_validate(tampered)
    result = qualification.evaluate(fixture.company_id, EvaluateRequest(
        confirmed=True, http_audit_id=http.id, browser_audit_id=captured.id),
        campaign_source_run_id=source.run_id)
    assert result.outcome == expected_outcome
    refs = [e for e in result.evidence if e.kind == 'browser']
    assert refs and all(e.parent_id == captured.id and e.source_url == fixture.target for e in refs)


def test_foreign_wrong_and_blocked_browser_targets_denied(workspace, monkeypatch):
    _, audit, browser, _ = workspace
    lumen, cedar, sable = FIXTURES
    a = audit.run(lumen.company_id, AuditRequest(request_id='lumen', confirmed=True, fixture='broken'))
    b = audit.run(cedar.company_id, AuditRequest(request_id='cedar', confirmed=True, fixture='healthy'))
    blocked = audit.run(sable.company_id, AuditRequest(request_id='sable', confirmed=True, fixture='blocked'))

    def forbidden(*args, **kwargs):
        pytest.fail('Invalid browser request must not start Chromium')

    monkeypatch.setattr('vsph_leads.browser_audit.service.capture_bounded', forbidden)
    with pytest.raises(ValueError, match='fixture not available'):
        browser.run(lumen.company_id, request_for(a, 'healthy'))
    with pytest.raises(LookupError):
        browser.run(lumen.company_id, request_for(b, 'broken'))
    with pytest.raises(ValueError, match='recording is not available'):
        browser.run(sable.company_id, request_for(blocked, 'blocked'))
