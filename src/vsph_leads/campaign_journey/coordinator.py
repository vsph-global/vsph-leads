"""Internal automatic HTTP/browser/contact/adaptive campaign progression over the existing worker.

Steps use committed child ownership and idempotent assessment insertion. No
network acquisition, live inference, or implicit public execution endpoint.
All research effects use bounded synthetic handlers.
"""
from datetime import datetime, timedelta, timezone
import json
import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ..discovery.service import DiscoveryService
from ..durable_run.contracts import AdaptiveJobResult, BrowserJobResult, ContactJobResult, JobResult, TERMINAL_RUNS
from ..browser_audit.capture import CAMPAIGN_BROWSER_FIXTURES
from ..adaptive_research.preflight import mock_preflight, eligible as mock_eligible
from ..provider_settings.adapters import ProviderFailure
from ..durable_run.service import DurableRunService
from ..http_audit.campaign_fixtures import match_fixture
from ..http_audit.service import eligibility
from ..qualification.contracts import EvaluateRequest
from ..qualification.service import QualificationService
from .budget import Allowance, BudgetExceeded, remaining
from .child_jobs import CampaignChildJobs
from .discovery_stage import CampaignDiscovery, TERMINAL, _row, _terminate, append_event
from .store import CampaignConflict, CampaignRunRead, CampaignStore, _run
from .fencing import ParentLease, check_lease, claim, release


class CampaignCoordinator:
    def __init__(self, engine: Engine, discovery: DiscoveryService,
                 durable: DurableRunService, qualification: QualificationService):
        if qualification.engine is not engine:
            raise ValueError('Campaign and qualification engines must match.')
        self.store = CampaignStore(engine)
        self.discovery = discovery
        self.durable = durable
        self.qualification = qualification
        self.source = CampaignDiscovery(engine, discovery)
        self.children = CampaignChildJobs(engine, discovery, durable)

    def activate(self, run_id: str, *, confirmed: bool = False) -> CampaignRunRead:
        """Internal activation only; caller must already have a frozen confirmed snapshot."""
        if confirmed is not True:
            raise CampaignConflict('Explicit automatic campaign confirmation required.')
        with self.store._write() as conn:
            return self._activate_in_transaction(conn, run_id)

    def _activate_in_transaction(self, conn, run_id: str) -> CampaignRunRead:
        if conn.engine is not self.store.engine or not conn.in_transaction():
            raise ValueError('Active campaign transaction required.')
        row = _row(conn, run_id)
        run = _run(row)
        active = conn.execute(text("""
            SELECT 1 FROM campaign_activations WHERE campaign_run_id = :id
        """), {'id': run_id}).scalar_one_or_none()
        if active:
            return run
        if run.status != 'queued' or row['lease_owner'] is not None:
            raise CampaignConflict('Only a fresh queued snapshot may be activated.')
        if run.config.source_requests != 1:
            raise CampaignConflict('Only the bounded recorded source is enabled.')
        if 'adaptive' in run.config.stages:
            try:
                supported = (run.config.provider in ('openai','ollama')
                             and mock_eligible(mock_preflight(run.config.provider),
                                               run.config.provider, run.config.model_id))
            except (ProviderFailure, ValueError):
                supported = False
            if not supported:
                raise CampaignConflict('Mock capability preflight failed.')
        elif run.config.provider != 'none':
            raise CampaignConflict('Provider selection requires the adaptive stage.')
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(text("""
            INSERT INTO campaign_activations (campaign_run_id, activated_at) VALUES (:id, :now)
        """), dict(id=run_id, now=now))
        append_event(conn, run_id, 'CAMPAIGN_ACTIVATED', {}, now)
        return run

    def active_ids(self) -> list[str]:
        with self.store.engine.connect() as conn:
            return list(conn.execute(text("""
                SELECT r.id FROM campaign_runs r JOIN campaign_activations a ON a.campaign_run_id = r.id
                WHERE r.status IN ('queued','running','cancelling')
                ORDER BY a.activated_at,r.id LIMIT 100
            """)).scalars())

    def _state(self, conn, run_id):
        run = _run(_row(conn, run_id))
        active = conn.execute(text("""
            SELECT 1 FROM campaign_activations WHERE campaign_run_id = :id
        """), {'id': run_id}).scalar_one_or_none()
        if active is None:
            raise CampaignConflict('Campaign is not activated.')
        candidate = conn.execute(text("""
            SELECT * FROM campaign_candidates WHERE campaign_run_id = :id
            AND status IN ('pending','running') ORDER BY position LIMIT 1
        """), {'id': run_id}).mappings().one_or_none()
        linked = conn.execute(text("""
            SELECT * FROM campaign_children WHERE campaign_run_id = :id AND reconciled_at IS NULL
        """), {'id': run_id}).mappings().one_or_none()
        qualified = conn.execute(text("""
            SELECT count(*) FROM campaign_candidates WHERE campaign_run_id = :id AND status = 'qualified'
        """), {'id': run_id}).scalar_one()
        return run, candidate, linked, qualified

    def _finish(self, run_id, status, reason, lease):
        with self.store._write() as conn:
            run, _, linked, _ = self._state(conn, run_id)
            if run.status in TERMINAL:
                return run
            check_lease(conn, run_id, lease)
            if linked is not None:
                return run
            if run.status == 'cancelling':
                status, reason = 'cancelled', 'cancelled_by_user'
            now = datetime.now(timezone.utc).isoformat()
            candidate_status = 'cancelled' if status == 'cancelled' else 'skipped'
            unfinished = conn.execute(text("""
                SELECT company_id FROM campaign_candidates WHERE campaign_run_id=:id
                AND status IN ('pending','running') ORDER BY position
            """), {'id': run_id}).scalars().all()
            conn.execute(text("""
                UPDATE campaign_candidates SET status = :status, reason = :reason, updated_at = :now
                WHERE campaign_run_id = :id AND status IN ('pending','running')
            """), dict(id=run_id, status=candidate_status, reason=reason, now=now))
            for company_id in unfinished:
                append_event(conn, run_id, 'CANDIDATE_TERMINATED', dict(company_id=company_id,
                    status=candidate_status, reason=reason, assessment_id=None), now)
            return _terminate(conn, run_id, status, reason, now)

    def _record_candidate(self, run_id, company_id, status, reason, lease):
        with self.store._write() as conn:
            self._record_candidate_in_transaction(conn, run_id, company_id, status, reason, lease)

    def _record_candidate_in_transaction(self, conn, run_id, company_id, status, reason, lease, assessment=None):
        check_lease(conn, run_id, lease)
        run, candidate, linked, _ = self._state(conn, run_id)
        if run.status != 'running' or candidate is None or candidate['company_id'] != company_id or linked:
            raise CampaignConflict('Candidate no longer owns the active assessment scope.')
        now_dt = datetime.now(timezone.utc)
        if assessment is not None and (now_dt >= run.deadline_at or (
                candidate['started_at'] and now_dt >= datetime.fromisoformat(candidate['started_at'])
                + timedelta(seconds=run.config.candidate_seconds))):
            raise CampaignConflict('Assessment publication deadline exceeded.')
        now = now_dt.isoformat()
        if assessment is not None and (assessment.company_id != company_id or assessment.outcome.value != status):
            raise CampaignConflict('Assessment scope or outcome mismatch.')
        assessment_id = assessment.assessment_id if assessment else None
        conn.execute(text("""
            UPDATE campaign_candidates SET status = :status, reason = :reason,
                assessment_id = :assessment, updated_at = :now
            WHERE campaign_run_id = :id AND company_id = :company
        """), dict(id=run_id, company=company_id, status=status, reason=reason,
                   assessment=assessment_id, now=now))
        append_event(conn, run_id, 'CANDIDATE_TERMINATED', {
            'company_id': company_id, 'status': status, 'reason': reason,
            'assessment_id': assessment_id}, now)

    def cancel(self, run_id: str) -> CampaignRunRead:
        with self.store._write() as conn:
            run, _, _, _ = self._state(conn, run_id)
            if run.status in TERMINAL or run.status == 'cancelling':
                return run
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(text("""
                UPDATE campaign_runs SET status = 'cancelling', stop_reason = 'cancelled_by_user', updated_at = :now
                WHERE id = :id
            """), dict(id=run_id, now=now))
            append_event(conn, run_id, 'CANCELLATION_REQUESTED', {}, now)
            return _run(_row(conn, run_id))

    def _owned(self, run_id, company_id, stage):
        with self.store.engine.connect() as conn:
            link = self.children._link(conn, run_id, company_id, stage)
            if link is None:
                return None
            if link['reconciled_at'] is None:
                raise CampaignConflict('Child has not been reconciled.')
            return self.children._child(conn, link)

    def _evaluate(self, run, company_id, http, contact, reason, lease, adaptive=None, browser=None):
        # All explicit evidence IDs originate from reconciled owned children.
        audit_id = http.job.result.audit_id if http and isinstance(http.job.result, JobResult) else None
        contact_id = (contact.job.result.contact_run_id if contact and contact.status in ('completed','partial')
                      and isinstance(contact.job.result, ContactJobResult) else None)
        adaptive_id = (adaptive.id if adaptive and adaptive.status in ('completed','partial')
                       and isinstance(adaptive.job.result, AdaptiveJobResult) else None)
        browser_id = (browser.job.result.browser_audit_id if browser and browser.status in ('completed','partial')
                      and isinstance(browser.job.result, BrowserJobResult) else None)
        if run.source_run_id is None:
            raise CampaignConflict('Qualification requires committed campaign source evidence.')
        def publish(conn, assessment):
            self._record_candidate_in_transaction(conn, run.id, company_id,
                assessment.outcome.value, reason, lease, assessment)

        self.qualification.evaluate(company_id,
            EvaluateRequest(confirmed=True, http_audit_id=audit_id, adaptive_run_id=adaptive_id,
                            browser_audit_id=browser_id),
            campaign_source_run_id=run.source_run_id, campaign_contact_run_id=contact_id,
            campaign_publish=publish)

    def advance(self, run_id: str) -> bool:
        lease = claim(self.store, run_id)
        if lease is None:
            return False
        try:
            return self._advance(run_id, lease)
        finally:
            release(self.store, lease)

    def _advance(self, run_id: str, lease: ParentLease) -> bool:
        """Perform one replayable transition; return False when waiting or terminal.

        Child execution itself remains in the durable worker. Transactional
        operations reject stale state; callers can retry after concurrent progress.
        """
        with self.store.engine.connect() as conn:
            conn.exec_driver_sql('BEGIN')
            check_lease(conn, run_id, lease)
            run, candidate, linked, qualified = self._state(conn, run_id)
        if run.status in TERMINAL:
            return False
        now = datetime.now(timezone.utc)
        expired = now >= run.deadline_at
        candidate_expired = bool(candidate and candidate['started_at'] and now >= (
            datetime.fromisoformat(candidate['started_at']) + timedelta(seconds=run.config.candidate_seconds)))
        if linked:
            child = self.durable.get_run(linked['child_run_id'])
            if child.status in TERMINAL_RUNS:
                self.children.reconcile(run_id, linked['company_id'], linked['stage'], lease=lease)
                return True
            if run.status == 'cancelling' or expired or candidate_expired:
                if child.status != 'cancelling':
                    with self.store._write() as conn:
                        check_lease(conn, run_id, lease)
                        self.durable.store.request_cancel_in_transaction(conn, child.id)
                    return True
            return False
        if run.status == 'cancelling':
            self._finish(run_id, 'cancelled', 'cancelled_by_user', lease)
            return True
        if expired:
            self._finish(run_id, 'partial', 'deadline_exceeded', lease)
            return True
        if run.status == 'queued':
            self.source.advance_discovery(run_id, lease=lease)
            return True
        if qualified >= run.config.opportunity_target:
            self._finish(run_id, 'completed', 'opportunity_target_reached', lease)
            return True
        if candidate is None:
            with self.store.engine.connect() as conn:
                failed = conn.execute(text("""
                    SELECT count(*) FROM campaign_candidates WHERE campaign_run_id = :id
                    AND (status IN ('failed','skipped','cancelled') OR reason IN (
                        'http_unavailable','contact_unavailable','contact_budget_exhausted',
                        'adaptive_unavailable','adaptive_budget_exhausted',
                        'browser_unavailable','browser_budget_exhausted'))
                """), {'id': run_id}).scalar_one()
                raw = conn.execute(text("""
                    SELECT payload_json FROM campaign_events WHERE campaign_run_id=:id
                    AND event_type='DISCOVERY_COMPLETED'
                """), {'id':run_id}).scalar_one_or_none()
                source = json.loads(raw) if raw else {}
                budget_skips = conn.execute(text("""
                    SELECT count(*) FROM campaign_candidates WHERE campaign_run_id=:id
                    AND reason='resource_budget_exhausted'
                """), {'id':run_id}).scalar_one()
                available = remaining(run.config.campaign_limit, self.source._reservations(conn, run_id))
            reason = ('resource_budget_exhausted' if budget_skips and not
                      Allowance(http_requests=run.config.http_requests, tool_calls=1).fits(available)
                      else 'candidate_limit_reached' if source.get('next_cursor') is not None
                      else 'candidate_queue_exhausted')
            self._finish(run_id, 'partial' if failed else 'completed', reason, lease)
            return True
        company_id = candidate['company_id']
        if candidate_expired:
            self._record_candidate(run_id, company_id, 'skipped', 'candidate_deadline_exceeded', lease)
            return True
        company = self.discovery.get(company_id)
        if company is None:
            self._record_candidate(run_id, company_id, 'failed', 'company_unavailable', lease)
            return True
        if match_fixture(company) is None or eligibility(company).status != 'supported_fixture':
            self._evaluate(run, company_id, None, None, 'unresolved_fixture_identity', lease)
            return True
        http = self._owned(run_id, company_id, 'http')
        if http is None:
            try:
                self.children.dispatch(run_id, company_id, 'http', lease=lease)
            except BudgetExceeded:
                self._record_candidate(run_id, company_id, 'skipped', 'resource_budget_exhausted', lease)
            return True
        if http.status not in ('completed','partial') or not isinstance(http.job.result, JobResult):
            self._evaluate(run, company_id, http, None, 'http_unavailable', lease)
            return True
        browser = self._owned(run_id, company_id, 'browser')
        if run.config.browser and browser is None:
            parent_audit = self.durable.audit.get_audit(company_id, http.job.result.audit_id)
            if (parent_audit.website_target not in CAMPAIGN_BROWSER_FIXTURES
                    or not any(o.check_id == 'A-01' and o.status == 'pass'
                               and o.source_url == parent_audit.website_target for o in parent_audit.observations)):
                self._evaluate(run, company_id, http, None, 'browser_unavailable', lease)
                return True
            try:
                self.children.dispatch(run_id, company_id, 'browser', lease=lease)
            except BudgetExceeded:
                self._evaluate(run, company_id, http, None, 'browser_budget_exhausted', lease)
            return True
        if browser is not None and (browser.status not in ('completed','partial')
                                    or not isinstance(browser.job.result, BrowserJobResult)):
            self._evaluate(run, company_id, http, None, 'browser_unavailable', lease)
            return True
        adaptive = self._owned(run_id, company_id, 'adaptive')
        if 'adaptive' in run.config.stages and adaptive is None:
            try:
                self.children.dispatch(run_id, company_id, 'adaptive', lease=lease)
            except BudgetExceeded:
                self._evaluate(run, company_id, http, None, 'adaptive_budget_exhausted', lease, browser=browser)
            return True
        if adaptive is not None and (adaptive.status not in ('completed','partial')
                                     or not isinstance(adaptive.job.result, AdaptiveJobResult)):
            self._evaluate(run, company_id, http, None, 'adaptive_unavailable', lease, browser=browser)
            return True
        contact = self._owned(run_id, company_id, 'contact')
        if 'contact' in run.config.stages and contact is None:
            try:
                self.children.dispatch(run_id, company_id, 'contact', lease=lease)
            except BudgetExceeded:
                self._evaluate(run, company_id, http, None, 'contact_budget_exhausted', lease, adaptive=adaptive, browser=browser)
            return True
        self._evaluate(run, company_id, http, contact,
                       'research_evaluated' if contact is None or contact.status in ('completed','partial')
                       else 'contact_unavailable', lease, adaptive=adaptive, browser=browser)
        return True

    def _record_step_failure(self, run_id: str) -> bool:
        """Isolate candidate-level missing/invalid evidence without fabricating a result."""
        lease = claim(self.store, run_id)
        if lease is None:
            return False
        try:
            with self.store.engine.connect() as conn:
                conn.exec_driver_sql('BEGIN')
                run, candidate, linked, _ = self._state(conn, run_id)
            if run.status in TERMINAL or linked is not None:
                return False
            if run.status == 'cancelling':
                self._finish(run_id, 'cancelled', 'cancelled_by_user', lease)
            elif run.status == 'running' and candidate is not None:
                self._record_candidate(run_id, candidate['company_id'], 'failed',
                                       'candidate_evidence_unavailable', lease)
            else:
                self._finish(run_id, 'failed', 'campaign_step_unavailable', lease)
            return True
        finally:
            release(self.store, lease)

    def tick(self) -> bool:
        """Advance each activated campaign once; expected concurrent conflicts retry."""
        progressed = False
        for run_id in self.active_ids():
            try:
                progressed = self.advance(run_id) or progressed
            except CampaignConflict:
                # A competing process may have advanced/cancelled the snapshot.
                # Do not turn a conflict into a fabricated terminal assessment.
                continue
            except (LookupError, ValueError):
                logging.getLogger(__name__).warning('Campaign step could not validate persisted scope: %s', run_id)
                try:
                    progressed = self._record_step_failure(run_id) or progressed
                except CampaignConflict:
                    continue
        return progressed
