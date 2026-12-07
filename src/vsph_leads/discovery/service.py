import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, or_, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import Engine

from .contracts import CompanyPage, CompanyRead, EvidenceRead, ImportResult, Seed


class DiscoveryService:
    def __init__(self, engine: Engine):
        self.engine = engine
        metadata = MetaData()
        self.companies = Table('companies', metadata, autoload_with=engine)
        self.evidence = Table('seed_evidence', metadata, autoload_with=engine)

    def _read(self, row) -> CompanyRead:
        return CompanyRead(
            id=row.id, business_name=row.business_name, website_url=row.website_url,
            website_status='candidate_unverified' if row.website_url else 'not_discovered',
            industry=row.industry, city=row.city, region=row.region, country=row.country,
            evidence=[EvidenceRead(id=row.evidence_id, company_id=row.id, source_url=row.source_url,
                                   attribution=row.attribution, observed_at=row.observed_at)],
        )

    def _select(self):
        c, e = self.companies, self.evidence
        return select(c, e.c.id.label('evidence_id'), e.c.source_url, e.c.attribution, e.c.observed_at).join(e)

    def import_seed(self, seed: Seed) -> ImportResult:
        # Exact normalized synthetic seed identity only: never merge similar names or shared domains.
        payload = seed.model_dump()
        key = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        company_id = str(uuid5(NAMESPACE_URL, 'vsph:synthetic-seed:v1:' + key))
        evidence_id = str(uuid5(NAMESPACE_URL, 'vsph:seed-evidence:v1:' + company_id))
        with self.engine.begin() as connection:
            result = connection.execute(insert(self.companies).values(
                id=company_id, **seed.model_dump(exclude={'source_url', 'attribution'})
            ).on_conflict_do_nothing(index_elements=['id']))
            created = result.rowcount == 1
            if created:
                connection.execute(insert(self.evidence).values(
                    id=evidence_id, company_id=company_id, source_url=seed.source_url,
                    attribution=seed.attribution, observed_at=datetime.now(timezone.utc).isoformat(),
                ))
            row = connection.execute(self._select().where(self.companies.c.id == company_id)).one()
            return ImportResult(created=created, business=self._read(row))

    def get(self, company_id: str) -> CompanyRead | None:
        with self.engine.connect() as connection:
            row = connection.execute(self._select().where(self.companies.c.id == company_id)).one_or_none()
            return self._read(row) if row is not None else None

    def search(self, q: str = '', limit: int = 50, offset: int = 0) -> CompanyPage:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000 or len(q) > 200:
            raise ValueError('Search bounds exceeded')
        c = self.companies.c
        query = self._select()
        if q.strip():
            query = query.where(or_(*(column.icontains(q.strip(), autoescape=True)
                                     for column in (c.business_name, c.website_url, c.industry, c.city, c.region, c.country))))
        with self.engine.connect() as connection:
            total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            rows = connection.execute(query.order_by(c.business_name, c.id).limit(limit).offset(offset)).all()
            return CompanyPage(items=[self._read(row) for row in rows], total=total, limit=limit, offset=offset)
