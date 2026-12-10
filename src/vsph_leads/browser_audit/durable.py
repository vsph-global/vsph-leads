"""Durable offline browser effect, with conservative recovery after intent."""
from ..durable_run.contracts import (
    BrowserCheckpoint, BrowserJobResult, BrowserRunConfig, BudgetUsage,
)
from ..durable_run.store import LeasedJob, RunStore, StaleLease
from ..http_audit.campaign_fixtures import match_fixture
from .capture import CAMPAIGN_BROWSER_FIXTURES
from .contracts import BrowserRequest
from .service import BrowserAuditService, identifier


class BrowserJobHandler:
    name = 'synthetic_browser_audit_v1'

    def __init__(self, browser: BrowserAuditService):
        self.browser = browser

    def _finish(self, store, leased, result, reason, cancelled=False):
        status = ('cancelled' if cancelled else 'failed' if result is None
                  or result.browser_status == 'error' else result.browser_status)
        job_status = 'succeeded' if status in ('completed', 'partial') else status
        events = []
        if result is not None:
            events.append(('TOOL_COMPLETED' if status in ('completed','partial','cancelled')
                           else 'TOOL_FAILED', result.event_payload()))
        elif not cancelled:
            events.append(('TOOL_FAILED', {'code': reason}))
        events += [('JOB_TERMINATED', {'status': job_status}),
                   ('RUN_TERMINATED', {'status': status, 'stop_reason': reason})]
        store.finish(leased, job_status, status, reason, result,
                     BudgetUsage(tool_calls=int(result is not None)), events, honor_cancel=True)

    def execute(self, store: RunStore, leased: LeasedJob) -> None:
        run = store.get_run(leased.run_id)
        if run is None:
            return
        config = run.config
        checkpoint = run.job.checkpoint
        if run.status == 'cancelling' and checkpoint is None:
            store.cancel_leased(leased)
            return
        try:
            if (not isinstance(config, BrowserRunConfig) or config.company_id != leased.company_id
                    or config.limits.model_decisions != 0 or config.limits.http_requests != 0
                    or config.limits.tool_calls != 1):
                raise ValueError('Invalid browser job scope')
            company = self.browser.discovery.get(config.company_id)
            fixture = None if company is None else match_fixture(company)
            if (fixture is None or fixture.target != config.website_target
                    or CAMPAIGN_BROWSER_FIXTURES.get(config.website_target) != config.fixture):
                raise ValueError('Invalid campaign browser fixture')
            spec = BrowserRequest(request_id=leased.job_id, confirmed=True,
                                  http_audit_id=config.http_audit_id,
                                  http_evidence_id=config.http_evidence_id, fixture=config.fixture)
            audit_id = identifier(f'vsph:browser-audit:v1:{config.company_id}:{leased.job_id}')
            if checkpoint is not None:
                if (not isinstance(checkpoint, BrowserCheckpoint)
                        or checkpoint.browser_request_id != leased.job_id
                        or (checkpoint.phase == 'browser_result' and checkpoint.browser_audit_id != audit_id)):
                    raise ValueError('Invalid browser checkpoint')
                # A previous worker may already have launched Chromium. Read only
                # the immutable committed result; never rerun an uncertain effect.
                with self.browser.engine.connect() as conn:
                    conn.exec_driver_sql('BEGIN')
                    captured = self.browser._existing(conn, config.company_id, audit_id, spec)
                if captured is None:
                    self._finish(store, leased, None, 'browser_interrupted_ambiguous',
                                 cancelled=run.status == 'cancelling')
                    return
            else:
                intent = BrowserCheckpoint(phase='browser_intent', browser_request_id=leased.job_id)
                store.save_checkpoint(leased, intent)
                if not store.browser_dispatch_guard(leased, intent):
                    self._finish(store, leased, None, 'cancelled_by_user', cancelled=True)
                    return
                store.tool_event(leased, 'TOOL_STARTED', {'handler': self.name})
                captured = self.browser.run(config.company_id, spec)
            if (captured.id != audit_id or captured.company_id != config.company_id
                    or captured.website_target != config.website_target
                    or captured.http_audit_id != config.http_audit_id
                    or captured.http_evidence_id != config.http_evidence_id
                    or captured.fixture != config.fixture):
                raise ValueError('Browser result scope mismatch')
            result = BrowserJobResult(browser_audit_id=captured.id, http_audit_id=config.http_audit_id,
                                      browser_status=captured.status, captures=len(captured.captures))
            store.save_checkpoint(leased, BrowserCheckpoint(phase='browser_result',
                browser_request_id=leased.job_id, browser_audit_id=captured.id))
        except StaleLease:
            raise
        except Exception:
            # No authoritative terminal result: parent must retain the entire
            # reserved browser allowance rather than infer that no effect occurred.
            self._finish(store, leased, None, 'browser_handler_failed')
            return
        self._finish(store, leased, result, 'browser_' + result.browser_status)
