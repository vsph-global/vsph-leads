import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import MetaData, Table, func, or_, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import Engine

from .contracts import CompanyPage, CompanyRead, EvidenceRead, ImportResult, Seed, SourceDetailsRead, SourceObservationRead
from .source import RecordedCandidate, RecordedSourceAdapter, SourceRequest, SourceResult, stable_id


class DiscoveryService:
    def __init__(self, engine: Engine):
        self.engine = engine
        metadata = MetaData()
        self.companies = Table('companies', metadata, autoload_with=engine)
        self.evidence = Table('seed_evidence', metadata, autoload_with=engine)
        self.records = Table('source_records', metadata, autoload_with=engine)
        self.observations = Table('source_observations', metadata, autoload_with=engine)
        self.runs = Table('source_runs', metadata, autoload_with=engine)

    def _read(self, connection, row) -> CompanyRead:
        seed = connection.execute(select(self.evidence).where(self.evidence.c.company_id == row.id)).one_or_none()
        evidence = [] if seed is None else [EvidenceRead(id=seed.id, company_id=row.id, source_url=seed.source_url,
                                   attribution=seed.attribution, observed_at=seed.observed_at)]
        observations = self._source_observations(connection, row.id)
        details = None
        if observations:
            websites = {o.website_url for o in observations if o.website_url}
            cities = {o.city.casefold() for o in observations if o.city}
            regions = {o.region.casefold() for o in observations if o.region}
            countries = {o.country.casefold() for o in observations if o.country}
            names_by_record: dict[str, set[str]] = {}
            for o in observations:
                names_by_record.setdefault(o.candidate_id, set()).add(o.business_name.casefold())
            conflict = (len(websites) > 1 or len(cities) > 1 or len(regions) > 1 or len(countries) > 1
                        or any(len(names) > 1 for names in names_by_record.values())
                        or any(o.resolution_note.startswith('ambiguous:') for o in observations))
            details = SourceDetailsRead(
                identity_resolution='ambiguous' if conflict else ('source_linked' if len(names_by_record) > 1 else 'unresolved'),
                website_resolution='ambiguous' if len(websites) > 1 else ('candidate_unverified' if websites else 'not_discovered'),
                observations=observations,
            )
        return CompanyRead(id=row.id, business_name=row.business_name, website_url=row.website_url,
                           website_status='candidate_unverified' if row.website_url else 'not_discovered',
                           industry=row.industry, city=row.city, region=row.region, country=row.country,
                           evidence=evidence, source_details=details)

    def _source_observations(self, connection, company_id: str) -> list[SourceObservationRead]:
        r, o, run = self.records, self.observations, self.runs
        query = (select(o, r.c.source_id, r.c.external_id, run.c.result_json)
                 .select_from(o.join(r, o.c.record_id == r.c.id).join(run, o.c.run_id == run.c.id))
                 .where(r.c.company_id == company_id).order_by(o.c.observed_at, o.c.id))
        result = []
        for row in connection.execute(query):
            payload = json.loads(row.payload_json)
            execution = json.loads(row.result_json)
            result.append(SourceObservationRead(id=row.id, candidate_id=row.record_id, company_id=company_id,
                source_id=row.source_id, external_id=row.external_id, resolution_note=row.resolution_note,
                run_id=row.run_id, query=execution['query'], policy_version=execution['policy_version'],
                **{k: v for k, v in payload.items() if k != 'external_id'}))
        return result

    def import_seed(self, seed: Seed) -> ImportResult:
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
            row = connection.execute(select(self.companies).where(self.companies.c.id == company_id)).one()
            return ImportResult(created=created, business=self._read(connection, row))

    def import_live(self, run_id: str, query: str, provider: str, model: str, leads: list[dict]) -> list[str]:
        """Persist only server-owned, verified live results selected by the user.

        Stable identity is tied to name and source, not fuzzy merging across
        domains. The exact observed fields and their public source links are
        recorded as live observations, not synthetic contact verification.
        """
        source_id = 'live_public_web_v1'
        result = {'query': query, 'policy_version': 'live-public-v1', 'provider': provider, 'model': model}
        company_ids = []
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            try:
                connection.execute(insert(self.runs).values(id=run_id,
                    result_json=json.dumps(result, sort_keys=True)).on_conflict_do_nothing(index_elements=['id']))
                for lead in leads:
                    name = lead['name'].strip()
                    source_url = lead['source_url']
                    external_id = stable_id('live-business', name.casefold(), source_url)
                    company_id = stable_id('source-company', source_id, external_id)
                    record_id = stable_id('source-record', source_id, external_id)
                    payload = dict(external_id=external_id, business_name=name, website_url=lead.get('website'),
                        source_url=source_url, observed_at=lead['observed_at'],
                        attribution='Live public-web research (field evidence checked)',
                        industry=None, city=None, region=None, country=None, alias_of=None,
                        website_hint_status='candidate_unverified' if lead.get('website') else 'not_discovered',
                        live_details={**{k: lead[k] for k in ('location', 'phone', 'email', 'person', 'role',
                            'linkedin', 'instagram', 'size') if lead.get(k)}, 'field_sources': lead['field_sources']})
                    connection.execute(insert(self.companies).values(id=company_id, business_name=name,
                        website_url=lead.get('website')).on_conflict_do_nothing(index_elements=['id']))
                    connection.execute(insert(self.records).values(id=record_id, source_id=source_id,
                        external_id=external_id, company_id=company_id).on_conflict_do_nothing(index_elements=['id']))
                    observation_id = stable_id('source-observation', record_id, run_id, payload)
                    connection.execute(insert(self.observations).values(id=observation_id, record_id=record_id,
                        run_id=run_id, payload_json=json.dumps(payload, sort_keys=True), observed_at=lead['observed_at'],
                        resolution_note='Live result saved by operator; identity unresolved')
                        .on_conflict_do_nothing(index_elements=['id']))
                    if company_id not in company_ids:
                        company_ids.append(company_id)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        return company_ids

    def discover(self, request: SourceRequest) -> SourceResult:
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            try:
                result = self.discover_in_transaction(connection, request)
                connection.commit()
                return result
            except BaseException:
                connection.rollback()
                raise

    def discover_in_transaction(self, connection, request: SourceRequest) -> SourceResult:
        """Replay the fixed in-memory source in a caller-owned immediate transaction.

        Only the recorded adapter is supported. Never use this seam for network
        acquisition. The caller owns commit/rollback, including campaign links.
        """
        if not connection.in_transaction() or connection.engine is not self.engine:
            raise ValueError('An active transaction on the discovery engine is required.')
        acquisition = RecordedSourceAdapter().acquire(request)
        run_id = stable_id('recorded-run', request.model_dump(), acquisition.model_dump(mode='json'))
        result = SourceResult(run_id=run_id, source_id=request.source_id, query=request.query,
                              status=acquisition.status, candidate_count=len(acquisition.candidates),
                              rejections=acquisition.rejections, limitations=acquisition.limitations,
                              next_cursor=acquisition.next_cursor, requests_used=acquisition.requests_used,
                              request_limit=request.request_limit, candidate_limit=request.candidate_limit,
                              city=request.city, industry=request.industry, cursor=request.cursor)
        if not acquisition.requests_used:
            return result
        previous = connection.execute(select(self.runs.c.result_json).where(self.runs.c.id == run_id)).scalar_one_or_none()
        if previous is not None:
            return SourceResult.model_validate_json(previous)
        connection.execute(insert(self.runs).values(id=run_id, result_json=result.model_dump_json()))
        for candidate in acquisition.candidates:
            company_id = self._persist_candidate(connection, request.source_id, candidate, run_id)
            if company_id not in result.company_ids:
                result.company_ids.append(company_id)
        connection.execute(self.runs.update().where(self.runs.c.id == run_id).values(result_json=result.model_dump_json()))
        return result

    def _persist_candidate(self, connection, source_id: str, candidate: RecordedCandidate, run_id: str) -> str:
        record_id = stable_id('source-record', source_id, candidate.external_id)
        existing = connection.execute(select(self.records.c.company_id).where(self.records.c.id == record_id)).scalar_one_or_none()
        target = None
        note = 'stable source record' if existing else 'new unresolved source record'
        if candidate.alias_of:
            target_id = stable_id('source-record', source_id, candidate.alias_of)
            target = connection.execute(select(self.records.c.company_id).where(self.records.c.id == target_id)).scalar_one_or_none()
            if target is None:
                note = 'ambiguous: alias target not stored'
            elif existing is not None and existing != target:
                note = 'ambiguous: alias conflicts with existing mapping'
            else:
                observations = self._source_observations(connection, target)
                # Explicit recorded alias plus compatible location/site evidence. Never match by domain or name alone.
                fields = ('city', 'region', 'country', 'website_url')
                incompatible = any(getattr(candidate, field) and getattr(obs, field)
                    and getattr(candidate, field).casefold() != getattr(obs, field).casefold()
                    for field in fields for obs in observations)
                corroborated = any(candidate.city and obs.city and candidate.city.casefold() == obs.city.casefold()
                    and candidate.website_url and candidate.website_url == obs.website_url for obs in observations)
                if incompatible or not corroborated:
                    note = 'ambiguous: alias evidence insufficient or conflicting'
                    target = None
                else:
                    note = 'supported recorded alias'
        company_id = existing or (target if note == 'supported recorded alias' else None)
        if company_id is None:
            company_id = stable_id('source-company', source_id, candidate.external_id)
            connection.execute(insert(self.companies).values(id=company_id,
                **candidate.model_dump(include={'business_name', 'website_url', 'industry', 'city', 'region', 'country'})))
        if existing is None:
            connection.execute(insert(self.records).values(id=record_id, source_id=source_id,
                external_id=candidate.external_id, company_id=company_id))
        payload = candidate.model_dump(mode='json')
        observation_id = stable_id('source-observation', record_id, run_id, payload)
        connection.execute(insert(self.observations).values(id=observation_id, record_id=record_id,
            run_id=run_id, payload_json=json.dumps(payload, sort_keys=True), observed_at=candidate.observed_at,
            resolution_note=note).on_conflict_do_nothing(index_elements=['id']))
        return company_id

    def get(self, company_id: str) -> CompanyRead | None:
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(select(self.companies).where(self.companies.c.id == company_id)).one_or_none()
            return self._read(connection, row) if row is not None else None

    def live_text_match(self, company_column, q: str):
        """Match actual observed location/contact text without assigning inferred facets."""
        records, observations = self.records, self.observations
        fields = ('location', 'phone', 'email', 'person', 'role', 'linkedin', 'instagram', 'size')
        return (select(records.c.id)
                .select_from(records.join(observations, records.c.id == observations.c.record_id))
                .where(records.c.company_id == company_column,
                       records.c.source_id == 'live_public_web_v1',
                       or_(*(func.json_extract(observations.c.payload_json, '$.live_details.' + field)
                             .icontains(q.strip(), autoescape=True) for field in fields)))
                .correlate(company_column.table).exists())

    def search(self, q: str = '', limit: int = 50, offset: int = 0) -> CompanyPage:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000 or len(q) > 200:
            raise ValueError('Search bounds exceeded')
        c = self.companies.c
        query = select(self.companies)
        if q.strip():
            query = query.where(or_(self.live_text_match(c.id, q),
                *(column.icontains(q.strip(), autoescape=True)
                  for column in (c.business_name, c.website_url, c.industry, c.city, c.region, c.country))))
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            rows = connection.execute(query.order_by(c.business_name, c.id).limit(limit).offset(offset)).all()
            return CompanyPage(items=[self._read(connection, row) for row in rows], total=total, limit=limit, offset=offset)
