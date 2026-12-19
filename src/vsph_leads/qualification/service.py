"""Qualification over selected authoritative local read seams, never model scores."""
import hashlib
import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Callable
from uuid import NAMESPACE_URL, uuid5
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from .contracts import (
    AuditScopeRead, EvaluateRequest, EvidenceRef, FactorRead, GateRead,
    OpportunityPage, OpportunityRead,
)
from .rules import QualificationRulesSnapshot, approved_rules
from .scoring import DEFAULT_WEIGHTS, RUBRIC_VERSION, Confidence, Gate, GateStatus, Outcome, ScoreFactors, calculate

if TYPE_CHECKING:
    from ..browser_audit.service import BrowserAuditService
    from ..contact_research.service import ContactService
    from ..discovery.service import DiscoveryService
    from ..durable_run.service import DurableRunService
    from ..http_audit.service import AuditService

# Only demonstrably material measured findings are mapped. Missing contact paths,
# noindex, metadata and unavailable pages alone are not accepted as service demand.
MAPPING = {('http-v1', 'A-07'): 'Sampled public navigation failure',
           ('browser-v1', 'A-07'): 'Sampled public navigation failure',
           ('browser-v1', 'A-06'): 'Measured document overflow'}
CONFIDENCE_ORDER = {Confidence.HIGH: 0, Confidence.MEDIUM: 1,
                    Confidence.LOW: 2, Confidence.UNKNOWN: 3}


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError('Evidence timestamp is not timezone-aware')
    return value.astimezone(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return _utc(value).isoformat(timespec='microseconds') if value else None


def _uid(value: str) -> str:
    return str(uuid5(NAMESPACE_URL, 'vsph:qualification:' + value))


class QualificationService:
    def __init__(self, engine: Engine, discovery: 'DiscoveryService', http: 'AuditService',
                 browser: 'BrowserAuditService', durable: 'DurableRunService', contacts: 'ContactService'):
        self.engine = engine
        self.discovery = discovery
        self.http = http
        self.browser = browser
        self.durable = durable
        self.contacts = contacts

    def evaluate(self, company_id: str, spec: EvaluateRequest, *,
                 campaign_source_run_id: str | None = None,
                 campaign_contact_run_id: str | None = None,
                 campaign_rules: QualificationRulesSnapshot | None = None,
                 campaign_publish: Callable[[Connection, OpportunityRead], None] | None = None) -> OpportunityRead:
        scoped = campaign_source_run_id is not None
        if not scoped and (campaign_contact_run_id is not None or campaign_publish is not None):
            raise ValueError('Campaign contact selection requires a source run scope.')
        if not spec.confirmed:
            raise ValueError('Explicit synthetic evaluation confirmation required')
        if not scoped and campaign_rules is not None:
            raise ValueError('Campaign rules require a campaign source scope.')
        if scoped:
            rules = campaign_rules
        else:
            with self.engine.connect() as conn:
                rules = approved_rules(conn)
        weights = DEFAULT_WEIGHTS if rules is None else rules.weights.model_dump()
        company = self.discovery.get(company_id)
        if company is None or company.id != company_id:
            raise LookupError('Company not found')
        if spec.browser_audit_id and not spec.http_audit_id or spec.adaptive_run_id and not spec.http_audit_id:
            raise ValueError('Select the associated HTTP audit first')
        if scoped:
            from ..http_audit.service import eligibility as resolve_eligibility
            eligibility = resolve_eligibility(company)
            if (company.source_details is None or not any(
                    item.run_id == campaign_source_run_id for item in company.source_details.observations)):
                raise LookupError('Company not in selected campaign source run.')
        else:
            http_page = self.http.history(company_id, limit=20)
            eligibility = http_page.eligibility
        now = datetime.now(timezone.utc)
        fixture = eligibility.status == 'supported_fixture'
        refs: list[EvidenceRef] = []
        health: list[AuditScopeRead] = []
        limitations = ['Synthetic fixture only; no verified real-world business or commercial demand.',
                       'Experimental rubric and service mapping; not calibrated or a probability of sale.']
        evidence_problem = False

        def add(ref: EvidenceRef) -> bool:
            nonlocal evidence_problem
            try:
                valid = (ref.company_id == company_id and _utc(ref.captured_at) <= now
                         and ref.id not in {item.id for item in refs})
                if ref.source_url is not None:
                    url = urlsplit(ref.source_url)
                    valid = valid and url.scheme in ('http', 'https') and bool(url.hostname and url.hostname.endswith('.test'))
                    valid = valid and url.username is None and url.password is None
                elif ref.kind != 'identity':
                    valid = False
            except ValueError:
                valid = False
            if not valid:
                evidence_problem = True
                return False
            refs.append(ref)
            return True

        identity_ids: list[str] = []
        for item in ([] if scoped else company.evidence):
            if add(EvidenceRef(id=item.id, company_id=item.company_id, kind='identity',
                               source_url=item.source_url, captured_at=item.observed_at,
                               status=item.verification_status, observation=item.attribution,
                               limitation='Unverified stored synthetic seed.')):
                identity_ids.append(item.id)
        if company.source_details:
            for item in company.source_details.observations:
                if scoped and item.run_id != campaign_source_run_id:
                    continue
                if add(EvidenceRef(id=item.id, company_id=item.company_id, kind='identity',
                                   source_url=item.source_url, captured_at=item.observed_at,
                                   parent_id=item.run_id, status=item.verification_status,
                                   observation=item.resolution_note,
                                   limitation='Recorded source; not independent identity verification.')):
                    identity_ids.append(item.id)

        http = None
        if spec.http_audit_id:
            http = (self.http.get_audit(company_id, spec.http_audit_id) if scoped else
                    next((a for a in http_page.items if a.id == spec.http_audit_id), None))
            if http is None or http.company_id != company_id:
                raise LookupError('HTTP audit not in bounded company history')
            health.append(AuditScopeRead(id=http.id, kind='http', status=http.status,
                                         measured_checks=http.measured_checks, intended_checks=http.intended_checks,
                                         completed_at=http.completed_at))
            if (http.catalog_version != 'http-v1' or http.policy_version != 'synthetic-http-v1'
                    or (fixture and http.website_target != eligibility.target)):
                evidence_problem = True
            if ({o.check_id for o in http.observations} != {f'A-{i:02d}' for i in range(1, 15)}
                    or len({o.check_id for o in http.observations if o.coverage == 'measured_fixture'}) != http.measured_checks):
                evidence_problem = True
                limitations.append('HTTP observation catalog or measured coverage is incomplete.')
            for item in http.observations:
                try:
                    saved = self.http.get_evidence(company_id, http.id, item.evidence_id)
                    if saved != item or item.company_id != company_id or item.audit_id != http.id:
                        raise ValueError('Evidence scope mismatch')
                except (LookupError, ValueError):
                    evidence_problem = True
                    continue
                add(EvidenceRef(id=item.evidence_id, company_id=item.company_id, kind='http',
                                parent_id=http.id, source_url=item.source_url, captured_at=item.captured_at,
                                status=item.status, coverage=item.coverage,
                                observation=item.excerpt, limitation=item.limitation,
                                check_id=item.check_id, version=item.check_version))

        if spec.browser_audit_id:
            if scoped:
                browser = self.browser._audit(company_id, spec.browser_audit_id)
            else:
                page = self.browser.history(company_id, limit=20)
                browser = next((a for a in page.items if a.id == spec.browser_audit_id), None)
            if browser is None or browser.company_id != company_id:
                raise LookupError('Browser audit not in bounded company history')
            if (http is None or browser.http_audit_id != http.id
                    or browser.http_evidence_id not in {r.id for r in refs if r.kind == 'http'}):
                raise ValueError('Browser audit is not associated with selected HTTP evidence')
            if (browser.catalog_version != 'browser-v1' or browser.policy_version != 'offline-fixture-v1'
                    or browser.website_target != http.website_target):
                evidence_problem = True
            measured = 0
            for capture in browser.captures:
                try:
                    self.browser.get_artifact(company_id, browser.id, capture.artifact.id)
                except (LookupError, ValueError, OSError):
                    evidence_problem = True
                    limitations.append('A required browser artifact could not be validated.')
                    continue
                for item in capture.observations:
                    try:
                        saved = self.browser.get_evidence(company_id, browser.id, item.evidence_id)
                        if (saved != item or item.company_id != company_id or item.audit_id != browser.id
                                or item.artifact_id != capture.artifact.id):
                            raise ValueError('Browser evidence scope mismatch')
                    except (LookupError, ValueError):
                        evidence_problem = True
                        continue
                    if add(EvidenceRef(id=item.evidence_id, company_id=item.company_id, kind='browser',
                                       parent_id=browser.id, source_url=item.source_url, captured_at=item.captured_at,
                                       status=item.status, coverage=item.coverage,
                                       observation=item.excerpt, limitation=item.limitation,
                                       check_id=item.check_id, version=item.check_version,
                                       viewport=item.viewport, artifact_id=item.artifact_id)):
                        measured += int(item.coverage == 'measured_fixture')
            health.append(AuditScopeRead(id=browser.id, kind='browser', status=browser.status,
                                         measured_checks=measured, intended_checks=10,
                                         completed_at=browser.completed_at))

        adaptive_findings: list[str] = []
        if spec.adaptive_run_id:
            from ..durable_run.contracts import AdaptiveJobResult, AdaptiveRunConfig
            run = self.durable.get_run(spec.adaptive_run_id)
            if run.company_id != company_id:
                raise LookupError('Adaptive run not in company scope')
            if (not isinstance(run.config, AdaptiveRunConfig) or http is None
                    or run.config.company_id != company_id or run.config.audit_id != http.id):
                raise ValueError('Adaptive run does not match selected HTTP audit')
            result = run.job.result
            if isinstance(result, AdaptiveJobResult) and result.audit_id == http.id:
                valid_ids = {r.id for r in refs if r.kind == 'http' and r.status == 'finding' and r.coverage == 'measured_fixture'}
                stored = {r.id: r for r in refs if r.kind == 'http'}
                frozen_ids = {r.evidence_id for r in run.config.scope if r.company_id == company_id
                              and r.audit_id == http.id and r.evidence_id in stored
                              and (r.check_id, r.status, r.coverage, r.source_url, r.excerpt, r.limitation) ==
                              (stored[r.evidence_id].check_id, stored[r.evidence_id].status,
                               stored[r.evidence_id].coverage, stored[r.evidence_id].source_url,
                               stored[r.evidence_id].observation, stored[r.evidence_id].limitation)}
                if not set(result.findings) <= valid_ids & frozen_ids:
                    evidence_problem = True
                    limitations.append('Adaptive finding references could not be reproduced.')
                else:
                    adaptive_findings = sorted(set(result.findings))
            else:
                limitations.append('No completed supported adaptive assessment available.')
            limitations.append('Mocked adaptive findings do not add independent evidence or commercial intent.')

        if scoped:
            contact_page = (self.contacts.run_page(company_id, campaign_contact_run_id)
                            if campaign_contact_run_id is not None else None)
            limitations.append('Contact evidence is restricted to the selected campaign run; no current-view fallback.')
        else:
            contact_page = self.contacts.page(company_id, limit=100)
        contact_ids: list[str] = []
        roles: list[str] = []
        for item in (contact_page.items if contact_page is not None else []):
            if item.support != 'supported' or item.retention != 'synthetic_only':
                evidence_problem = True
                continue
            if add(EvidenceRef(id=item.id, company_id=item.company_id, kind='contact',
                               parent_id=campaign_contact_run_id if scoped else None,
                               source_url=item.source_url, captured_at=item.last_observed_at,
                               status='supported', observation=item.relevance_reason,
                               limitation='; '.join(item.limitations))):
                (contact_ids if item.kind == 'channel' else roles).append(item.id)
        for item in (contact_page.unknown_items if contact_page is not None else []):
            add(EvidenceRef(id=item.id, company_id=item.company_id, kind='contact',
                            parent_id=campaign_contact_run_id if scoped else None,
                            source_url=item.source_url, captured_at=item.captured_at,
                            status='unknown', observation=item.reason, limitation='; '.join(item.limitations)))
        contact_run_id = contact_page.latest.id if contact_page is not None and contact_page.latest else None
        contact_run_status = contact_page.latest.status if contact_page is not None and contact_page.latest else None
        if contact_page is not None and contact_page.total > len(contact_page.items):
            limitations.append('Contact availability reflects only the bounded stored page.')
        if not contact_ids:
            limitations.append('No supported public channel in the selected contact page; availability unknown.')

        measured_refs = [r for r in refs if (r.version, r.check_id) in MAPPING
                         and r.coverage == 'measured_fixture' and r.status in ('pass', 'finding')]
        groups: dict[tuple, set[str]] = {}
        for ref in measured_refs:
            groups.setdefault((ref.version, ref.check_id, ref.source_url, ref.viewport), set()).add(ref.status)
        contradictory = any(len(states) > 1 for states in groups.values())
        findings = [r for r in measured_refs if r.status == 'finding']
        findings_ids = sorted(r.id for r in findings)
        categories = sorted({MAPPING[(r.version, r.check_id)] for r in findings})
        if contradictory:
            evidence_problem = True
            limitations.append('Conflicting comparable measured observations require human review.')
        if evidence_problem:
            limitations.append('One or more scoped evidence records could not be verified.')
        # A negative decision is confined to the observed service rubric, never a claim
        # that the entire website is healthy. Missing coverage stays inconclusive.
        material_checked = bool(http and http.status == 'completed' and spec.browser_audit_id
                                and all(h.status == 'completed' for h in health)
                                and any(r.kind == 'http' and r.check_id == 'A-07' for r in measured_refs)
                                and all(r.coverage == 'measured_fixture' and r.status == 'pass'
                                        for r in refs if r.kind == 'http' and r.check_id == 'A-07')
                                and {r.viewport for r in measured_refs if r.check_id == 'A-06'} == {'desktop', 'mobile'}
                                and {r.viewport for r in measured_refs if r.kind == 'browser' and r.check_id == 'A-07'}
                                == {'desktop', 'mobile'})
        material = (GateStatus.UNKNOWN if evidence_problem else GateStatus.PASS if findings
                    else GateStatus.FAIL if material_checked else GateStatus.UNKNOWN)
        gate_rows = [
            GateRead(gate=Gate.IDENTITY, status=GateStatus.PASS if fixture and identity_ids else GateStatus.UNKNOWN,
                     reason=eligibility.reason + ' Eligibility is fixture-only.', evidence_ids=sorted(identity_ids)),
            GateRead(gate=Gate.SERVICE, status=material,
                     reason='Provisional navigation/responsive mapping only; no business-approved service catalog.',
                     evidence_ids=findings_ids),
            GateRead(gate=Gate.MATERIAL_ISSUE, status=material,
                     reason='; '.join(categories) if findings else 'No supported mapped issue in selected scope.',
                     evidence_ids=findings_ids),
            GateRead(gate=Gate.EVIDENCE, status=GateStatus.PASS if findings and not evidence_problem else
                     GateStatus.UNKNOWN if evidence_problem or not measured_refs else GateStatus.PASS,
                     reason='Selected evidence resolved through predecessor read interfaces.' if not evidence_problem else
                     'Evidence integrity or consistency requires review.', evidence_ids=sorted(r.id for r in measured_refs)),
            GateRead(gate=Gate.POLICY, status=GateStatus.FAIL if eligibility.status == 'policy_denied' else
                     GateStatus.PASS, reason='Restricted synthetic evaluation only; no external action.',
                     evidence_ids=sorted(identity_ids)),
        ]
        supported = bool(findings) and not evidence_problem and fixture
        multiple = len(categories) > 1
        factors = [
            FactorRead(name='improvement_need', weight=weights['improvement_need'], value=(90 if multiple else 70) if supported else None,
                       rationale='Two distinct mapped issue categories' if supported and multiple else
                       'One material measured issue category' if supported else 'Insufficient supported issue evidence',
                       evidence_ids=findings_ids if supported else []),
            FactorRead(name='service_fit', weight=weights['service_fit'], value=(90 if multiple else 80) if supported else None,
                       rationale='Direct provisional modernization mapping' if supported else 'Mapping not established',
                       evidence_ids=findings_ids if supported else []),
            FactorRead(name='commercial_potential', weight=weights['commercial_potential'], value=None,
                       rationale='No evidence of purchasing budget or commercial demand', evidence_ids=[]),
            FactorRead(name='contact_availability', weight=weights['contact_availability'], value=(80 if roles else 60) if contact_ids else None,
                       rationale='Supported public channel; not deliverability or intent' if contact_ids else
                       'No supported channel; unknown rather than zero', evidence_ids=sorted(contact_ids + roles) if contact_ids else []),
            FactorRead(name='evidence_quality', weight=weights['evidence_quality'], value=(80 if multiple else 60) if supported else None,
                       rationale='Measured controlled fixture, not independent real-world corroboration' if supported else
                       'Insufficient valid issue evidence', evidence_ids=findings_ids if supported else []),
        ]
        score = calculate(ScoreFactors(*(f.value for f in factors)),
                          {g.gate: g.status for g in gate_rows}, weights=weights,
                          rubric_version=rules.rubric_version if rules else RUBRIC_VERSION)
        confidence = Confidence.MEDIUM if supported else Confidence.LOW if evidence_problem else Confidence.UNKNOWN
        confidence_reason = ('Direct controlled measurements; independent evidence and real-world freshness unavailable.'
                             if supported else 'Contradictory or missing evidence.' if evidence_problem
                             else 'Material issue evidence is not established.')
        refs.sort(key=lambda r: (r.kind, r.id))
        opportunity_id = _uid(company_id + ':website-modernization')
        result = OpportunityRead(
            id=opportunity_id, assessment_id='pending', company_id=company_id, business_name=company.business_name,
            rubric_version=score.rubric_version, qualification_rules=rules, outcome=score.outcome, priority=score.priority,
            lower=score.lower, upper=score.upper, coverage=score.coverage, gates=gate_rows, factors=factors,
            evidence=refs, website_health=health, service_rationale='; '.join(categories) if findings else
            'No material mapped observation established.', confidence=confidence, confidence_reason=confidence_reason,
            sales_intent='inferred_need' if supported else 'unknown',
            contact_availability='supported_channel' if contact_ids else 'unknown',
            adaptive_run_id=spec.adaptive_run_id, adaptive_findings=adaptive_findings, contact_run_id=contact_run_id,
            contact_run_status=contact_run_status,
            evidence_recency=max((_utc(r.captured_at) for r in (findings or measured_refs)), default=None), evaluated_at=now,
            limitations=sorted(set(limitations)))
        # Hash only immutable assessment content; repeated identical evaluation retains
        # its original snapshot and timestamp. Changed evidence/version appends history.
        excluded = {'assessment_id', 'evaluated_at'}
        if rules is None:
            excluded.add('qualification_rules')  # preserve historical fixture assessment identity
        canonical = json.dumps(result.model_dump(mode='json', exclude=excluded),
                               sort_keys=True, separators=(',', ':'))
        assessment_id = _uid(hashlib.sha256(canonical.encode()).hexdigest())
        result = result.model_copy(update={'assessment_id': assessment_id})
        with self.engine.begin() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            conn.execute(text('''INSERT INTO opportunity_assessments
                (id, opportunity_id, company_id, evaluated_at, lower_bp, confidence_order, evidence_recency, outcome, snapshot_json)
                VALUES (:id,:opportunity_id,:company_id,:evaluated_at,:lower_bp,:confidence_order,:recency,:outcome,:snapshot)
                ON CONFLICT(id) DO NOTHING'''), dict(id=assessment_id, opportunity_id=opportunity_id,
                company_id=company_id, evaluated_at=_iso(now), lower_bp=round(score.lower * 100),
                confidence_order=CONFIDENCE_ORDER[confidence], recency=_iso(result.evidence_recency),
                outcome=score.outcome.value, snapshot=result.model_dump_json()))
            raw = conn.execute(text('SELECT snapshot_json FROM opportunity_assessments WHERE id=:id'),
                               {'id': assessment_id}).scalar_one()
            persisted = OpportunityRead.model_validate_json(raw)
            if campaign_publish is not None:
                campaign_publish(conn, persisted)
        return persisted

    def page(self, *, company_id: str | None = None, outcome: Outcome | None = None,
             limit: int = 25, offset: int = 0, opportunity_id: str | None = None,
             history: bool = False, q: str = '', industry: str | None = None,
             city: str | None = None, region: str | None = None, country: str | None = None,
             website: str | None = None) -> OpportunityPage:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid opportunity page bounds')
        if history and opportunity_id is None:
            raise ValueError('History must be scoped to an opportunity')
        if any(len(v) > 200 for v in (q, industry, city, region, country) if v is not None):
            raise ValueError('Opportunity search bounds exceeded')
        if website not in (None, 'candidate_unverified', 'not_discovered'):
            raise ValueError('Unsupported website filter')
        params = dict(company_id=company_id, outcome=outcome.value if outcome else None,
                      opportunity_id=opportunity_id, limit=limit, offset=offset, q=q.strip(),
                      industry=industry, city=city, region=region, country=country, website=website)
        scope = '''WITH records AS (SELECT *, ROW_NUMBER() OVER
                    (PARTITION BY opportunity_id ORDER BY evaluated_at DESC,id DESC) AS position
                    FROM opportunity_assessments),
                    selected AS (SELECT records.*, c.industry AS company_industry
                    FROM records LEFT JOIN companies c ON c.id=records.company_id WHERE
                    (:company_id IS NULL OR records.company_id=:company_id)
                    AND (:opportunity_id IS NULL OR opportunity_id=:opportunity_id)
                    AND (:outcome IS NULL OR outcome=:outcome)
                    AND (:q='' OR instr(lower(coalesce(c.business_name,'')),lower(:q))>0
                        OR instr(lower(coalesce(c.website_url,'')),lower(:q))>0
                        OR instr(lower(coalesce(c.industry,'')),lower(:q))>0
                        OR instr(lower(coalesce(c.city,'')),lower(:q))>0
                        OR instr(lower(coalesce(c.region,'')),lower(:q))>0
                        OR instr(lower(coalesce(c.country,'')),lower(:q))>0
                        OR instr(lower(coalesce(json_extract(records.snapshot_json,'$.service_label'),'')),lower(:q))>0)
                    AND (:industry IS NULL OR lower(c.industry)=lower(trim(:industry)))
                    AND (:city IS NULL OR lower(c.city)=lower(trim(:city)))
                    AND (:region IS NULL OR lower(c.region)=lower(trim(:region)))
                    AND (:country IS NULL OR lower(c.country)=lower(trim(:country)))
                    AND (:website IS NULL OR (c.id IS NOT NULL AND
                         ((:website='candidate_unverified' AND c.website_url IS NOT NULL)
                         OR (:website='not_discovered' AND c.website_url IS NULL))))'''
        scope += ')' if history else ' AND position=1)'
        order = ('evaluated_at DESC,id DESC' if history else
                 "CASE outcome WHEN 'qualified' THEN 0 WHEN 'inconclusive' THEN 1 ELSE 2 END,"
                 'lower_bp DESC,confidence_order,evidence_recency DESC,opportunity_id')
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            total = conn.execute(text(scope+' SELECT COUNT(*) FROM selected'), params).scalar_one()
            rows = conn.execute(text(scope+' SELECT snapshot_json,company_id,company_industry FROM selected ORDER BY '+order+
                                     ' LIMIT :limit OFFSET :offset'), params).all()
        return OpportunityPage(items=[OpportunityRead.model_validate_json(row.snapshot_json) for row in rows],
                               total=total, limit=limit, offset=offset,
                               company_industries={row.company_id: row.company_industry for row in rows})

    def get(self, opportunity_id: str) -> OpportunityRead:
        page = self.page(opportunity_id=opportunity_id, limit=1)
        if not page.items:
            raise LookupError('Opportunity not found')
        return page.items[0]
