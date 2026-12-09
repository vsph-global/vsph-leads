"""Contact-research application service: fixture replay, atomic provenance, current view."""
import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, select, text
from sqlalchemy.engine import Engine

from ..discovery.service import DiscoveryService
from ..http_audit.service import eligibility
from .contracts import (ContactPage, ContactRead, ContactRequest, ContactRunRead,
                        ContactUnknownRead)
from .extract import ROLES, extract
from .fixtures import STAMP, document

LIMITATIONS = ['Synthetic fixture replay only; no live fetch, mailbox verification or deliverability claim.']
CAPTURED = datetime.fromisoformat(STAMP.replace('Z', '+00:00'))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _time(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _read_contact(row) -> ContactRead:
    return ContactRead(id=row.id, company_id=row.company_id, kind=row.kind, value=row.value,
                       role_rank=row.role_rank, source_url=row.source_url,
                       attribution=row.attribution, captured_at=_time(row.captured_at),
                       excerpt=row.excerpt, relevance_reason=row.relevance_reason,
                       limitations=json.loads(row.limitations_json),
                       first_observed_at=_time(row.first_observed_at),
                       last_observed_at=_time(row.last_observed_at))


def _read_unknown(row) -> ContactUnknownRead:
    return ContactUnknownRead(id=row.id, company_id=row.company_id, source_url=row.source_url,
                              captured_at=_time(row.captured_at), excerpt=row.excerpt,
                              reason=row.reason, limitations=json.loads(row.limitations_json))


def _read_run(row) -> ContactRunRead:
    return ContactRunRead(id=row.id, company_id=row.company_id, job_id=row.job_id,
                          scenario=row.scenario, status=row.status, pages_used=row.pages_used,
                          supported_count=row.supported_count, unknown_count=row.unknown_count,
                          captured_at=_time(row.captured_at),
                          limitations=json.loads(row.limitations_json))


class ContactService:
    def __init__(self, engine: Engine, discovery: DiscoveryService):
        self.engine, self.discovery = engine, discovery
        meta = MetaData()
        self.runs = Table('contact_runs', meta, autoload_with=engine)
        self.contacts = Table('contacts', meta, autoload_with=engine)
        self.unknowns = Table('contact_unknowns', meta, autoload_with=engine)

    def _company(self, company_id: str):
        company = self.discovery.get(company_id)
        if company is None:
            raise LookupError('Company not found')
        return company

    def eligibility(self, company_id: str):
        return eligibility(self._company(company_id))

    def _existing_run(self, connection, company_id: str, run_id: str,
                      request: ContactRequest) -> ContactRunRead | None:
        # Job IDs are globally unique, including across companies. Check the
        # same key as the database constraint under both read and write transactions.
        row = connection.execute(select(self.runs).where(
            self.runs.c.job_id == request.request_id)).one_or_none()
        if row is None:
            return None
        if row.company_id != company_id or row.id != run_id:
            raise ValueError('Contact request ID already belongs to a different company')
        if ContactRequest.model_validate_json(row.request_json) != request:
            raise ValueError('Request ID already used with a different configuration')
        return _read_run(row)

    def run(self, company_id: str, request: ContactRequest) -> ContactRunRead:
        if not request.confirmed:
            raise ValueError('Explicit synthetic contact-research confirmation required')
        target = self.eligibility(company_id)
        if target.status != 'supported_fixture' or target.target is None:
            raise ValueError(target.reason)
        run_id = str(uuid5(NAMESPACE_URL,
                           f'vsph:contact-run:v1:{company_id}:{request.request_id}'))
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            existing = self._existing_run(connection, company_id, run_id, request)
            connection.commit()
        if existing is not None:
            return existing

        recorded = document(request.scenario, request.page_limit, target.target)
        extracted = extract(recorded)
        supported = [item for item in extracted['contacts'] if item['status'] == 'supported']
        unknown = [item for item in extracted['contacts'] if item['status'] != 'supported']
        status = 'completed' if supported and not unknown else 'partial'
        pages_used = len(recorded['pages'])
        limitations = list(LIMITATIONS)
        if not supported:
            limitations.append('No supported public business channel or role was present in the supplied pages.')
        created = _now()
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            try:
                existing = self._existing_run(connection, company_id, run_id, request)
                if existing is not None:
                    connection.rollback()
                    return existing
                connection.execute(self.runs.insert().values(
                    id=run_id, company_id=company_id, job_id=request.request_id,
                    scenario=request.scenario, request_json=request.model_dump_json(),
                    status=status, pages_used=pages_used, supported_count=len(supported),
                    unknown_count=len(unknown), captured_at=_iso(CAPTURED),
                    limitations_json=json.dumps(limitations), created_at=_iso(created)))
                snapshot_items = []
                snapshot_unknowns = []
                for item in supported:
                    kind = 'channel' if 'channel' in item else 'role'
                    value = item[kind]
                    normalized = value.casefold()
                    rank = ROLES.get(normalized, 5) if kind == 'role' else 5
                    contact_id = str(uuid5(NAMESPACE_URL,
                                           f'vsph:contact:v1:{company_id}:{kind}:{normalized}'))
                    snapshot_items.append(ContactRead(
                        id=str(uuid5(NAMESPACE_URL, f'vsph:contact-observation:v1:{run_id}:{kind}:{normalized}')),
                        company_id=company_id, kind=kind, value=value, role_rank=rank,
                        source_url=item['source_url'], attribution='Synthetic contact fixture',
                        captured_at=_time(item['captured_at']), excerpt=item['excerpt'],
                        relevance_reason=item['relevance_reason'], limitations=item['limitations'],
                        first_observed_at=_time(item['captured_at']),
                        last_observed_at=_time(item['captured_at'])).model_dump(mode='json'))
                    previous = connection.execute(select(self.contacts).where(
                        self.contacts.c.id == contact_id)).one_or_none()
                    if previous is None:
                        connection.execute(self.contacts.insert().values(
                            id=contact_id, company_id=company_id, run_id=run_id, kind=kind,
                            value=value, normalized_value=normalized, role_rank=rank,
                            source_url=item['source_url'],
                            attribution='Synthetic contact fixture', captured_at=item['captured_at'],
                            excerpt=item['excerpt'], relevance_reason=item['relevance_reason'],
                            limitations_json=json.dumps(item['limitations']),
                            first_observed_at=item['captured_at'],
                            last_observed_at=item['captured_at']))
                    else:
                        first = min(previous.first_observed_at, item['captured_at'])
                        latest = max(previous.last_observed_at, item['captured_at'])
                        values = {'first_observed_at': first, 'last_observed_at': latest}
                        if item['captured_at'] >= previous.captured_at:
                            values.update(
                                run_id=run_id, value=value, role_rank=rank,
                                source_url=item['source_url'], captured_at=item['captured_at'],
                                excerpt=item['excerpt'],
                                relevance_reason=item['relevance_reason'],
                                limitations_json=json.dumps(item['limitations']))
                        connection.execute(self.contacts.update().where(
                            self.contacts.c.id == contact_id).values(**values))
                for item in unknown:
                    snapshot_unknowns.append(ContactUnknownRead(
                        id=str(uuid5(NAMESPACE_URL, f'vsph:contact-unknown:v1:{run_id}:{item["source_url"]}')),
                        company_id=company_id, source_url=item['source_url'],
                        captured_at=_time(item['captured_at']), excerpt=item['excerpt'],
                        reason=item['relevance_reason'], limitations=item['limitations']).model_dump(mode='json'))
                    connection.execute(self.unknowns.insert().values(
                        id=str(uuid5(NAMESPACE_URL,
                                     f'vsph:contact-unknown:v1:{run_id}:{item["source_url"]}')),
                        company_id=company_id, run_id=run_id, source_url=item['source_url'],
                        captured_at=item['captured_at'], excerpt=item['excerpt'],
                        reason=item['relevance_reason'],
                        limitations_json=json.dumps(item['limitations'])))
                connection.execute(text("""
                    INSERT INTO contact_run_snapshots (run_id, snapshot_json)
                    VALUES (:run, :snapshot)
                """), dict(run=run_id, snapshot=json.dumps({
                    'items': snapshot_items, 'unknown_items': snapshot_unknowns,
                }, sort_keys=True)))
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        with self.engine.connect() as connection:
            row = connection.execute(select(self.runs).where(self.runs.c.id == run_id)).one()
        return _read_run(row)

    def run_page(self, company_id: str, run_id: str) -> ContactPage:
        """Read the exact immutable run, never the current merged contact view."""
        target = self.eligibility(company_id)
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(select(self.runs).where(
                self.runs.c.id == run_id, self.runs.c.company_id == company_id)).one_or_none()
            if row is None:
                raise LookupError('Contact run not found in company scope')
            raw = connection.execute(text("""
                SELECT snapshot_json FROM contact_run_snapshots WHERE run_id = :id
            """), {'id': run_id}).scalar_one_or_none()
            if raw is None:
                raise ValueError('Historical contact run has no immutable evidence snapshot')
            saved = json.loads(raw)
            items = [ContactRead.model_validate(item) for item in saved['items']]
            unknowns = [ContactUnknownRead.model_validate(item) for item in saved['unknown_items']]
            if (len(items) != row.supported_count or len(unknowns) != row.unknown_count
                    or any(item.company_id != company_id for item in [*items, *unknowns])
                    or len({item.id for item in [*items, *unknowns]}) != len(items) + len(unknowns)):
                raise ValueError('Stored contact snapshot scope mismatch')
            run = _read_run(row)
        return ContactPage(eligibility=target, items=items, unknown_items=unknowns,
                           total=len(items), limit=100, offset=0, as_of=run.captured_at, latest=run)

    def page(self, company_id: str, limit: int = 50, offset: int = 0) -> ContactPage:
        company = self._company(company_id)
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise ValueError('Invalid page bounds')
        target = eligibility(company)
        query = select(self.contacts).where(self.contacts.c.company_id == company_id)
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            total = connection.execute(
                select(func.count()).select_from(query.subquery())).scalar_one()
            rows = connection.execute(query.order_by(self.contacts.c.role_rank,
                                                     self.contacts.c.normalized_value,
                                                     self.contacts.c.id)
                                      .limit(limit).offset(offset)).all()
            latest = connection.execute(select(self.runs)
                                        .where(self.runs.c.company_id == company_id)
                                        .order_by(self.runs.c.created_at.desc(),
                                                  self.runs.c.id).limit(1)).one_or_none()
            unknown = connection.execute(select(self.unknowns)
                                         .where(self.unknowns.c.run_id == latest.id)
                                         .order_by(self.unknowns.c.source_url)).all() if latest else []
            connection.commit()
        latest_read = _read_run(latest) if latest else None
        as_of = max((_time(row.last_observed_at) for row in rows), default=None)
        return ContactPage(eligibility=target, items=[_read_contact(row) for row in rows],
                           unknown_items=[_read_unknown(row) for row in unknown],
                           total=total, limit=limit, offset=offset,
                           as_of=as_of or (latest_read.captured_at if latest_read else None),
                           latest=latest_read)
