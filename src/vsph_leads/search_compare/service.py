"""Facet search and side-by-side comparison from stored read models; never writes."""
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import MetaData, Table, case, func, or_, select
from sqlalchemy.engine import Engine

from ..discovery.contracts import CompanyRead
from ..discovery.service import DiscoveryService
from ..http_audit.service import AuditService
from .contracts import (CompanySummary, Comparison, FacetValue, Facets, LatestAudit,
                        Scope, SummaryPage)

Sort = Literal['name', 'city', 'industry', 'country']
Website = Literal['candidate_unverified', 'not_discovered']
SORT_COLUMNS = {'name': 'business_name', 'city': 'city', 'industry': 'industry', 'country': 'country'}


class SearchCompareService:
    def __init__(self, engine: Engine, discovery: DiscoveryService, audit: AuditService):
        self.engine, self.discovery, self.audit = engine, discovery, audit
        self.companies = Table('companies', MetaData(), autoload_with=engine)

    def _summary(self, company: CompanyRead) -> CompanySummary:
        history = self.audit.history(company.id, 1, 0)
        latest = history.items[0] if history.items else None
        attributions: list[str] = []
        for entry in company.evidence:
            if entry.attribution not in attributions:
                attributions.append(entry.attribution)
        details = company.source_details
        source_attributions: list[str] = []
        if details:
            for observation in details.observations:
                if observation.attribution not in attributions:
                    attributions.append(observation.attribution)
                if observation.attribution not in source_attributions:
                    source_attributions.append(observation.attribution)
        live = next((o for o in reversed(details.observations)
                     if o.source_id == 'live_public_web_v1' and o.live_details), None) if details else None
        return CompanySummary(
            id=company.id, business_name=company.business_name, website_url=company.website_url,
            website_status=company.website_status,
            website_resolution=details.website_resolution if details else company.website_status,
            identity_resolution=details.identity_resolution if details else 'unresolved',
            industry=company.industry, city=company.city, region=company.region, country=company.country,
            source_observation_count=len(details.observations) if details else 0,
            evidence_count=len(company.evidence), attributions=attributions,
            source_attributions=source_attributions,
            latest_live_details=live.live_details if live else None,
            latest_live_source_url=live.source_url if live else None,
            latest_live_observed_at=live.observed_at if live else None,
            eligibility=history.eligibility,
            latest_audit=None if latest is None else LatestAudit(
                id=latest.id, status=latest.status, measured_checks=latest.measured_checks,
                intended_checks=latest.intended_checks, completed_at=latest.completed_at,
                limitations=latest.limitations))

    def _facets(self, connection) -> Facets:
        columns = self.companies.c

        def values(column) -> list[FacetValue]:
            rows = connection.execute(select(column, func.count()).where(column.is_not(None))
                                      .group_by(column).order_by(func.lower(column), column)).all()
            return [FacetValue(value=value, count=count) for value, count in rows]

        return Facets(industries=values(columns.industry), cities=values(columns.city),
                      regions=values(columns.region), countries=values(columns.country))

    def search(self, q: str = '', industry: str | None = None, city: str | None = None,
               region: str | None = None, country: str | None = None, website: Website | None = None,
               sort: Sort = 'name', limit: int = 25, offset: int = 0) -> SummaryPage:
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000 or len(q) > 200:
            raise ValueError('Search bounds exceeded')
        if sort not in SORT_COLUMNS or website not in (None, 'candidate_unverified', 'not_discovered'):
            raise ValueError('Unsupported search option')
        columns = self.companies.c
        query = select(columns.id)
        if q.strip():
            query = query.where(or_(self.discovery.live_text_match(columns.id, q), *(column.icontains(q.strip(), autoescape=True) for column in (
                columns.business_name, columns.website_url, columns.industry,
                columns.city, columns.region, columns.country))))
        for column, value in ((columns.industry, industry), (columns.city, city),
                              (columns.region, region), (columns.country, country)):
            if value is not None:
                query = query.where(func.lower(column) == value.strip().casefold())
        if website == 'candidate_unverified':
            query = query.where(columns.website_url.is_not(None))
        elif website == 'not_discovered':
            query = query.where(columns.website_url.is_(None))
        ordered = getattr(columns, SORT_COLUMNS[sort])
        order = (case((ordered.is_(None), 1), else_=0), func.lower(ordered), columns.id)
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            total = connection.execute(select(func.count()).select_from(query.subquery())).scalar_one()
            ids = connection.execute(query.order_by(*order).limit(limit).offset(offset)).scalars().all()
            facets = self._facets(connection)
        items = []
        for company_id in ids:
            company = self.discovery.get(company_id)
            if company is not None:
                items.append(self._summary(company))
        return SummaryPage(items=items, total=total, limit=limit, offset=offset,
                           as_of=datetime.now(timezone.utc), facets=facets,
                           scope=Scope(q=q, industry=industry, city=city, region=region, country=country,
                                       website=website, sort=sort))

    def compare(self, ids: list[str]) -> Comparison:
        unique = list(dict.fromkeys(ids))
        if not 2 <= len(unique) <= 5:
            raise ValueError('Select 2 to 5 companies to compare')
        items, missing = [], []
        for company_id in unique:
            company = self.discovery.get(company_id)
            if company is None:
                missing.append(company_id)
            else:
                items.append(self._summary(company))
        return Comparison(as_of=datetime.now(timezone.utc), items=items, missing=missing)
