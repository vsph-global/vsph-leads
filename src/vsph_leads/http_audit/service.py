"""Shared application service: eligible fictional association, atomic immutable evidence."""
import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.engine import Engine

from ..discovery.contracts import CompanyRead
from ..discovery.service import DiscoveryService
from .campaign_fixtures import match_fixture
from .checks import fixture_pages, screen
from .contracts import AuditPage, AuditRead, AuditRequest, Eligibility, ObservationRead
from .transport import TARGET, Replay, validated_url

# The exact published TCT-003 synthetic contract, not a general identity promotion.
FIXTURE_COMPANY = '8cfa50e0-19b8-518d-90f4-930801a7d103'
FIXTURE_EVIDENCE = '280d681a-4a57-56da-8b3b-d39324e9b8c1'


def eligibility(company: CompanyRead) -> Eligibility:
    details = company.source_details
    hints = {o.website_url for o in details.observations if o.website_url} if details else set()
    if company.website_url:
        hints.add(company.website_url)
    if len(hints)>1 or (details and details.website_resolution=='ambiguous'):
        return Eligibility(status='conflicting_website',reason='Stored website hints conflict.')
    if details and details.identity_resolution=='ambiguous':
        return Eligibility(status='ambiguous_identity',reason='Stored identity is ambiguous.')
    if not hints:
        return Eligibility(status='missing_website',reason='No website discovered; absence is not established.')
    target = next(iter(hints))
    try:
        target = validated_url(target)
    except ValueError:
        return Eligibility(status='policy_denied',reason='Target violates synthetic URL policy.')
    if (company.id == FIXTURE_COMPANY and target == TARGET and details is None
            and company.business_name == 'Aster Forge (fictional)' and company.city == 'Sample City'
            and any(e.id == FIXTURE_EVIDENCE and e.company_id == company.id
                    and e.source_url == 'https://seed.example.test/aster'
                    and e.attribution == 'Synthetic operator fixture' for e in company.evidence)):
        return Eligibility(status='supported_fixture',target=TARGET,
                           reason='Exact fictional contract association; not verified real-world identity.')
    association = match_fixture(company)
    if association is not None and target == association.target:
        return Eligibility(status='supported_fixture', target=target,
                           reason='Exact recorded campaign fixture association; not verified real-world identity.')
    return Eligibility(status='candidate_unverified',target=target,
                       reason='Website hint is not a resolved or approved fixture target.')


class AuditService:
    def __init__(self, engine: Engine, discovery: DiscoveryService):
        self.engine, self.discovery = engine, discovery
        meta = MetaData()
        self.audits = Table('http_audits',meta,autoload_with=engine)
        self.evidence = Table('http_audit_evidence',meta,autoload_with=engine)

    def _company(self, company_id: str) -> CompanyRead:
        company = self.discovery.get(company_id)
        if company is None: raise LookupError('Company not found')
        return company

    def _read(self, conn, raw: str) -> AuditRead:
        metadata = json.loads(raw)
        e = self.evidence.c
        records = conn.execute(select(e.observation_json).where(e.audit_id==metadata['id'],
            e.company_id==metadata['company_id']).order_by(e.ordinal)).scalars()
        observations = [ObservationRead.model_validate_json(record) for record in records]
        if not observations or any((o.audit_id,o.company_id)!=(metadata['id'],metadata['company_id'])
                                   for o in observations):
            raise ValueError('Stored audit evidence scope mismatch')
        return AuditRead.model_validate({**metadata,'observations':observations})

    def run(self, company_id: str, request: AuditRequest) -> AuditRead:
        if not request.confirmed:
            raise ValueError('Explicit synthetic replay confirmation required')
        target = eligibility(self._company(company_id))
        if target.status != 'supported_fixture' or target.target is None:
            raise ValueError(target.reason)
        audit_id = str(uuid5(NAMESPACE_URL, f'vsph:http-audit:v1:{company_id}:{request.request_id}'))
        with self.engine.connect() as conn:
            existing = conn.execute(select(self.audits.c.request_json,self.audits.c.result_json)
                                    .where(self.audits.c.id==audit_id)).one_or_none()
            if existing:
                if AuditRequest.model_validate_json(existing.request_json) != request:
                    raise ValueError('Request ID already used with a different configuration')
                return self._read(conn,existing.result_json)
        started = datetime.now(timezone.utc)
        replay = Replay(fixture_pages(request.fixture, target.target), request.request_limit, target=target.target)
        checks = screen(replay)
        captured = datetime.now(timezone.utc)
        observations = [ObservationRead(evidence_id=str(uuid5(NAMESPACE_URL,f'{audit_id}:{i}')),
            audit_id=audit_id,company_id=company_id,check_id=c.check_id,status=c.status,source_url=c.source_url,
            captured_at=captured,excerpt=c.excerpt,limitation=c.limitation,
            coverage='measured_fixture' if c.status in ('pass','finding') else 'unmeasured') for i,c in enumerate(checks)]
        home = observations[0].status
        status = 'blocked' if home=='blocked' else 'error' if home=='error' else 'partial' if (
            home!='pass' or any(o.status in ('blocked','error','unknown') or
            (o.check_id=='A-07' and o.status=='not_run') for o in observations)) else 'completed'
        result = AuditRead(id=audit_id,company_id=company_id,website_target=target.target,fixture=request.fixture,
            started_at=started,completed_at=captured,status=status,requests_used=replay.requests,
            request_limit=request.request_limit,recorded_elapsed_ms=replay.elapsed_ms,recorded_bytes=replay.bytes,
            measured_checks=len({o.check_id for o in observations if o.coverage=='measured_fixture'}),
            intended_checks=14,limitations=['Synthetic fixture only; capture time is replay time, not live observation.',
                'No network transport, live DNS/TLS, browser, health score or qualification.'],observations=observations)
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            existing = conn.execute(select(self.audits.c.request_json,self.audits.c.result_json)
                                    .where(self.audits.c.id==audit_id)).one_or_none()
            if existing:
                if AuditRequest.model_validate_json(existing.request_json) != request:
                    raise ValueError('Request ID already used with a different configuration')
                return self._read(conn,existing.result_json)
            conn.execute(self.audits.insert().values(id=audit_id,company_id=company_id,
                request_json=request.model_dump_json(),result_json=result.model_dump_json(exclude={'observations'}),completed_at=captured.isoformat()))
            conn.execute(self.evidence.insert(),[dict(id=o.evidence_id,audit_id=audit_id,company_id=company_id,
                ordinal=i,observation_json=o.model_dump_json()) for i,o in enumerate(observations)])
            conn.commit()
        return result

    def get_audit(self, company_id: str, audit_id: str) -> AuditRead:
        """Read a specific immutable audit, independent of history pagination."""
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            raw = conn.execute(select(self.audits.c.result_json).where(
                self.audits.c.company_id == company_id, self.audits.c.id == audit_id)).scalar_one_or_none()
            if raw is None:
                raise LookupError('HTTP audit not found in company scope')
            result = self._read(conn, raw)
            if result.id != audit_id or result.company_id != company_id:
                raise ValueError('Stored audit scope mismatch')
            return result

    def history(self, company_id: str, limit: int=10, offset: int=0) -> AuditPage:
        if not 1<=limit<=20 or not 0<=offset<=10000:
            raise ValueError('Invalid history bounds')
        target = eligibility(self._company(company_id))
        query = select(self.audits.c.result_json).where(self.audits.c.company_id==company_id)
        with self.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            total = conn.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            rows = conn.execute(query.order_by(self.audits.c.completed_at.desc(),self.audits.c.id).limit(limit).offset(offset)).scalars()
            return AuditPage(eligibility=target,items=[self._read(conn,r) for r in rows],total=total,limit=limit,offset=offset)

    def get_evidence(self, company_id: str, audit_id: str, evidence_id: str) -> ObservationRead:
        e = self.evidence.c
        with self.engine.connect() as conn:
            raw = conn.execute(select(e.observation_json).where(e.company_id==company_id,e.audit_id==audit_id,
                                                               e.id==evidence_id)).scalar_one_or_none()
        if raw is None:
            raise LookupError('Evidence not found')
        result = ObservationRead.model_validate_json(raw)
        if (result.company_id,result.audit_id,result.evidence_id)!=(company_id,audit_id,evidence_id):
            raise ValueError('Evidence scope mismatch')
        return result
