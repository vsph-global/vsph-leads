"""Read-only aggregate snapshot; reuse accepted company and audit read services."""
from datetime import datetime, timezone
from typing import get_args

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection, Engine

from ..browser_audit.service import BrowserAuditService
from ..discovery.service import DiscoveryService
from ..durable_run.contracts import RunStatus, TERMINAL_RUNS
from ..http_audit.service import AuditService
from ..qualification.service import QualificationService
from .contracts import (AuditSummary, CompanySummary, OverviewRead, RunCounts,
                        RunSummary, StageCounts, WorkspaceMetrics, QualificationSummary,
                        OpportunitySummary)

RECENT_LIMIT = 8
ACTIVE = tuple(s for s in get_args(RunStatus) if s not in TERMINAL_RUNS)
TERMINAL = tuple(s for s in get_args(RunStatus) if s in TERMINAL_RUNS)

# A measured HTTP observation or a stored browser capture is captured evidence,
# not an assertion that a real-world website or its identity is verified.
CAPTURED = """
SELECT company_id FROM http_audit_evidence
WHERE json_extract(observation_json, '$.coverage') = 'measured_fixture'
UNION
SELECT company_id FROM browser_artifacts
"""
ATTEMPTED = """
SELECT company_id FROM http_audits
UNION
SELECT company_id FROM browser_audits
"""
RECENT_COMPANIES = text(f"""
WITH activity AS (
    SELECT company_id, observed_at AS happened_at FROM seed_evidence
    UNION ALL
    SELECT r.company_id, o.observed_at FROM source_observations o
    JOIN source_records r ON r.id = o.record_id
    UNION ALL
    SELECT company_id, completed_at FROM http_audits
    UNION ALL
    SELECT company_id, completed_at FROM browser_audits
), latest AS (
    SELECT company_id, MAX(happened_at) AS last_activity_at
    FROM activity GROUP BY company_id
), captured AS ({CAPTURED})
SELECT c.id, latest.last_activity_at, captured.company_id IS NOT NULL AS has_capture
FROM companies c
LEFT JOIN latest ON latest.company_id = c.id
LEFT JOIN captured ON captured.company_id = c.id
ORDER BY latest.last_activity_at DESC, c.id ASC
LIMIT :limit
""")
RECENT_RUNS = text("""
SELECT r.id, r.company_id, c.business_name, r.status, r.stop_reason,
       json_extract(r.config_json, '$.handler') AS handler,
       r.updated_at, e.event_type AS last_event,
       r.event_sequence AS last_sequence
FROM runs r
JOIN companies c ON c.id = r.company_id
LEFT JOIN run_events e ON e.run_id = r.id AND e.sequence = r.event_sequence
WHERE r.status IN :states
ORDER BY r.updated_at DESC, r.id ASC
LIMIT :limit
""").bindparams(bindparam('states', expanding=True))


# TCT-017 latest disposition per scoped opportunity, separate from the
# qualification outcome. Saved/unsaved alone are not review decisions.
REVIEW_SCOPE = """
WITH opportunities AS (
    SELECT DISTINCT company_id, opportunity_id FROM opportunity_assessments
), reviews AS (
    SELECT company_id, opportunity_id, disposition, ROW_NUMBER() OVER (
        PARTITION BY company_id, opportunity_id ORDER BY created_at DESC, id DESC
    ) AS position FROM opportunity_reviews
), current_reviews AS (
    SELECT o.company_id, o.opportunity_id, r.disposition FROM opportunities o
    LEFT JOIN reviews r ON r.company_id = o.company_id
        AND r.opportunity_id = o.opportunity_id AND r.position = 1
)
"""


def _count(connection: Connection, sql: str) -> int:
    return connection.execute(text(sql)).scalar_one()


def _statuses(connection: Connection, sql: str, allowed: set[str]) -> dict[str, int]:
    counts = dict(connection.execute(text(sql)).tuples().all())
    if not counts.keys() <= allowed:
        raise ValueError('Unsupported persisted status')
    return counts


def _metrics(connection: Connection) -> WorkspaceMetrics:
    businesses = _count(connection, 'SELECT COUNT(*) FROM companies')
    attempted = _count(connection, f'SELECT COUNT(*) FROM ({ATTEMPTED})')
    captured = _count(connection, f'SELECT COUNT(*) FROM ({CAPTURED})')
    http = StageCounts(**_statuses(connection,
        "SELECT json_extract(result_json, '$.status'), COUNT(*) FROM http_audits GROUP BY 1",
        {'completed', 'partial', 'blocked', 'error'}))
    browser = StageCounts(**_statuses(connection,
        "SELECT json_extract(result_json, '$.status'), COUNT(*) FROM browser_audits GROUP BY 1",
        {'completed', 'partial', 'error'}))
    runs = RunCounts(**_statuses(connection, 'SELECT status, COUNT(*) FROM runs GROUP BY status',
                                 set(get_args(RunStatus))))
    return WorkspaceMetrics(businesses=businesses, companies_with_audit_attempts=attempted,
                            companies_with_audit_evidence=captured,
                            companies_without_audit_evidence=businesses-captured,
                            http=http, browser=browser, runs=runs)


class OverviewService:
    def __init__(self, engine: Engine, discovery: DiscoveryService,
                 audit: AuditService, browser: BrowserAuditService, qualification: QualificationService):
        self.engine = engine
        self.discovery = discovery
        self.audit = audit
        self.browser = browser
        self.qualification = qualification

    def _company(self, company_id: str, activity: str | None, has_capture: bool) -> CompanySummary:
        company = self.discovery.get(company_id)
        if company is None:
            raise LookupError('Stored company no longer available')
        http = self.audit.history(company_id, 1, 0)
        browser = self.browser.history(company_id, 1, 0)
        latest_http = http.items[0] if http.items else None
        latest_browser = browser.items[0] if browser.items else None
        details = company.source_details
        eligibility = http.eligibility.status
        if eligibility == 'conflicting_website':
            action = 'resolve_website'
        elif eligibility == 'ambiguous_identity':
            action = 'resolve_identity'
        elif eligibility == 'missing_website':
            action = 'review_missing_website'
        elif not has_capture:
            action = 'inspect_evidence_gap'
        elif latest_http or latest_browser:
            action = 'review_audit'
        else:
            action = None
        return CompanySummary(
            id=company.id, business_name=company.business_name, website_url=company.website_url,
            website_resolution=details.website_resolution if details else company.website_status,
            identity_resolution=details.identity_resolution if details else company.identity_status,
            source_observations=len(company.evidence) + (len(details.observations) if details else 0),
            last_activity_at=activity, has_captured_audit_evidence=has_capture,
            latest_http=AuditSummary(id=latest_http.id, status=latest_http.status,
                                    completed_at=latest_http.completed_at) if latest_http else None,
            latest_browser=AuditSummary(id=latest_browser.id, status=latest_browser.status,
                                       completed_at=latest_browser.completed_at) if latest_browser else None,
            next_action=action)

    def read(self) -> OverviewRead:
        # Exact aggregate and list membership snapshot, even with a worker writing.
        # Accepted detail readers use their own short transactions; report the
        # separate detail-read timestamp instead of claiming an atomic detail join.
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            metrics = _metrics(connection)
            as_of = datetime.now(timezone.utc)
            rows = connection.execute(RECENT_COMPANIES, {'limit': RECENT_LIMIT}).all()
            active = [RunSummary.model_validate(dict(row)) for row in connection.execute(
                RECENT_RUNS, {'states': ACTIVE, 'limit': RECENT_LIMIT}).mappings()]
            terminal = [RunSummary.model_validate(dict(row)) for row in connection.execute(
                RECENT_RUNS, {'states': TERMINAL, 'limit': RECENT_LIMIT}).mappings()]
        companies = [self._company(row.id, row.last_activity_at, bool(row.has_capture)) for row in rows]
        # Ranking comes from the accepted TCT-015 read service. Review totals
        # and displayed dispositions share a separate read transaction.
        page = self.qualification.page(limit=RECENT_LIMIT)
        with self.engine.connect() as connection:
            connection.exec_driver_sql('BEGIN')
            counts = dict(connection.execute(text(REVIEW_SCOPE +
                'SELECT disposition, COUNT(*) FROM current_reviews GROUP BY disposition')).tuples().all())
            if not counts.keys() <= {None, 'saved', 'unsaved', 'approved', 'rejected', 'deferred'}:
                raise ValueError('Unsupported persisted review disposition')
            total = sum(counts.values())
            if total != page.total:
                raise ValueError('Opportunity membership changed during overview read; retry')
            dispositions = {(row.company_id, row.opportunity_id): row.disposition
                for row in connection.execute(text(REVIEW_SCOPE +
                    'SELECT company_id, opportunity_id, disposition FROM current_reviews '
                    'WHERE opportunity_id IN :ids').bindparams(bindparam('ids', expanding=True)),
                    {'ids': [o.id for o in page.items]})}
            read_at = datetime.now(timezone.utc)
        qualification = QualificationSummary(total=total,
            pending_review=sum(counts.get(state, 0) for state in (None, 'saved', 'unsaved')),
            read_at=read_at, ranked=[
                OpportunitySummary(id=o.id, company_id=o.company_id, business_name=o.business_name,
                    outcome=o.outcome, review_disposition=dispositions[(o.company_id, o.id)],
                    lower=o.lower, upper=o.upper)
                for o in page.items])
        return OverviewRead(as_of=as_of, details_read_at=datetime.now(timezone.utc),
                            metrics=metrics, qualification=qualification, recent_companies=companies, active_runs=active,
                            recent_terminal_runs=terminal)
