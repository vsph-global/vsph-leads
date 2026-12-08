"""Human review of qualified opportunities: save/unsave membership and approve/reject/defer.

Reviews are independent of machine classification and evidence: they record a local
operator's disposition and reason without changing the stored opportunity outcome.
"""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .contracts import (ReviewDisposition, ReviewPage, ReviewRead, ReviewRequest,
                        REQUIRED_REASON)

LIMIT_MAX = 100
OFFSET_MAX = 10000


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


class ReviewService:
    def __init__(self, engine: Engine):
        self.engine = engine

    def _row(self, row) -> ReviewRead:
        return ReviewRead(id=row.id, opportunity_id=row.opportunity_id,
                          company_id=row.company_id, disposition=row.disposition,
                          reason=row.reason, operator=row.operator,
                          created_at=datetime.fromisoformat(row.created_at))

    def _opportunity_in_scope(self, company_id: str, opportunity_id: str) -> bool:
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(text(
                'SELECT 1 FROM opportunity_assessments'
                ' WHERE company_id=:c AND opportunity_id=:o LIMIT 1'),
                {'c': company_id, 'o': opportunity_id}).one_or_none()
            connection.commit()
        return row is not None

    def _company_exists(self, company_id: str) -> bool:
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(text(
                'SELECT 1 FROM companies WHERE id=:c LIMIT 1'), {'c': company_id}).one_or_none()
            connection.commit()
        return row is not None

    def save_review(self, company_id: str, opportunity_id: str,
                    request: ReviewRequest) -> ReviewRead:
        if not self._opportunity_in_scope(company_id, opportunity_id):
            raise LookupError('Opportunity not found for this company')
        if request.disposition in REQUIRED_REASON and not request.reason:
            raise ValueError('A reason is required for approved, rejected or deferred reviews.')
        now = _now()
        stamp = _iso(now)
        review_id = str(uuid4())
        # Idempotency: re-submitting the same disposition/reason/operator is a no-op;
        # a duplicate action returns the existing review instead of adding history.
        latest = self.get_review(company_id, opportunity_id)
        if (latest is not None
                and latest.disposition == request.disposition
                and latest.reason == request.reason
                and latest.operator == request.operator):
            return latest
        with self.engine.begin() as connection:
            connection.execute(text(
                'INSERT INTO opportunity_reviews'
                '(id, opportunity_id, company_id, disposition, reason, operator, created_at)'
                'VALUES (:id,:opportunity_id,:company_id,:disposition,:reason,:operator,:created_at)'),
                dict(id=review_id, opportunity_id=opportunity_id, company_id=company_id,
                     disposition=request.disposition, reason=request.reason,
                     operator=request.operator, created_at=stamp))
        return self.get_review(company_id, opportunity_id) or ReviewRead(
            id=review_id, opportunity_id=opportunity_id, company_id=company_id,
            disposition=request.disposition, reason=request.reason,
            operator=request.operator, created_at=now)

    def get_review(self, company_id: str, opportunity_id: str) -> ReviewRead | None:
        if not self._company_exists(company_id):
            raise LookupError('Company not found')
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            row = connection.execute(text(
                'SELECT id, opportunity_id, company_id, disposition, reason, operator, created_at'
                ' FROM opportunity_reviews'
                ' WHERE company_id=:c AND opportunity_id=:o'
                ' ORDER BY created_at DESC, id DESC LIMIT 1'),
                {'c': company_id, 'o': opportunity_id}).one_or_none()
            connection.commit()
        return None if row is None else self._row(row)

    def list_reviews(self, company_id: str, limit: int = 50,
                     offset: int = 0) -> tuple[list[ReviewRead], int]:
        if not self._company_exists(company_id):
            raise LookupError('Company not found')
        if not 1 <= limit <= LIMIT_MAX or not 0 <= offset <= OFFSET_MAX:
            raise ValueError('Invalid review page bounds')
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            total = connection.execute(text(
                'SELECT COUNT(*) FROM opportunity_reviews WHERE company_id=:c'),
                {'c': company_id}).scalar_one()
            rows = connection.execute(text(
                'SELECT id, opportunity_id, company_id, disposition, reason, operator, created_at'
                ' FROM opportunity_reviews WHERE company_id=:c'
                ' ORDER BY created_at DESC, id DESC LIMIT :l OFFSET :o'),
                {'c': company_id, 'l': limit, 'o': offset}).all()
            connection.commit()
        return [self._row(row) for row in rows], total
