"""Independent worker loop; the API only enqueues, this process executes."""
import time
from pathlib import Path
from uuid import uuid4

from sqlalchemy.engine import Engine

from ..contact_research.handler import ContactJobHandler
from ..adaptive_research.durable import AdaptiveJobHandler
from ..contact_research.service import ContactService
from ..discovery.service import DiscoveryService
from ..http_audit.service import AuditService
from ..campaign_journey.coordinator import CampaignCoordinator
from ..browser_audit.service import BrowserAuditService
from ..browser_audit.durable import BrowserJobHandler
from ..qualification.service import QualificationService
from .service import DurableRunService
from .heartbeat import publish
from .contracts import BudgetUsage
from .jobs import AuditJobHandler, JobContext, JobHandler
from .store import LeasedJob, RunStore, StaleLease

MAPPING = {
    'completed': ('succeeded', 'completed'),
    'partial': ('succeeded', 'partial'),
    'blocked': ('failed', 'failed'),
    'error': ('failed', 'failed'),
}


def _handlers(discovery: DiscoveryService, audit: AuditService) -> dict[str, JobHandler | AdaptiveJobHandler | BrowserJobHandler]:
    contact = ContactService(discovery.engine, discovery)
    return {handler.name: handler for handler in (AuditJobHandler(audit), ContactJobHandler(contact), AdaptiveJobHandler(audit))}


def _execute(store: RunStore, handlers: dict[str, JobHandler | AdaptiveJobHandler | BrowserJobHandler], leased: LeasedJob) -> None:
    run = store.get_run(leased.run_id)
    if run is None:
        return
    adaptive = handlers.get(run.config.handler)
    if isinstance(adaptive, BrowserJobHandler):
        adaptive.execute(store, leased)
        return
    if isinstance(adaptive, AdaptiveJobHandler):
        try:
            adaptive.execute(store, leased)
        except (ValueError, LookupError):
            # Refuse a structurally readable but inconsistent checkpoint.
            # Do not fabricate an assessment or reset already recorded usage.
            current = store.get_run(leased.run_id)
            if current is None:
                return
            cancelled = current.status == 'cancelling'
            status = 'cancelled' if cancelled else 'failed'
            reason = 'cancelled_by_user' if cancelled else 'invalid_adaptive_checkpoint'
            store.finish(leased, status, status, reason, None, current.budget,
                         [('JOB_TERMINATED', {'status': status, 'reason': reason}),
                          ('RUN_TERMINATED', {'status': status, 'stop_reason': reason})])
        return
    if run.status == 'cancelling':
        store.cancel_leased(leased)
        return
    handler = handlers.get(run.config.handler)
    if handler is None:
        store.finish(leased, 'failed', 'failed', 'unknown_handler', None, run.budget,
                     [('TOOL_FAILED', {'code': 'unknown_handler'}),
                      ('JOB_TERMINATED', {'status': 'failed'}),
                      ('RUN_TERMINATED', {'status': 'failed',
                                          'stop_reason': 'unknown_handler'})])
        return
    context = JobContext(job_id=leased.job_id, run_id=leased.run_id, config=run.config)
    try:
        intent = handler.intent(leased.job_id)
        store.save_checkpoint(leased, intent)
        if not store.effect_guard(leased):
            store.cancel_leased(leased)
            return
        store.tool_event(leased, 'TOOL_STARTED', {'handler': handler.name})
        result = handler.execute(context, run.config.limits, intent)
    except StaleLease:
        return
    except Exception:
        store.finish(leased, 'failed', 'failed', 'handler_failed', None, run.budget,
                     [('TOOL_FAILED', {'code': 'handler_failed'}),
                      ('JOB_TERMINATED', {'status': 'failed'}),
                      ('RUN_TERMINATED', {'status': 'failed',
                                          'stop_reason': 'handler_failed'})])
        return
    done = handler.checkpoint(leased.job_id, result)
    try:
        store.save_checkpoint(leased, done)
    except StaleLease:
        return
    usage = BudgetUsage(model_decisions=0, tool_calls=1,
                        http_requests=result.requests_used)
    current = store.get_run(leased.run_id)
    if current is not None and current.status == 'cancelling':
        store.finish(leased, 'cancelled', 'cancelled', 'cancelled_by_user', result, usage,
                     [('TOOL_COMPLETED', result.event_payload()),
                      ('JOB_TERMINATED', {'status': 'cancelled'}),
                      ('RUN_TERMINATED', {'status': 'cancelled',
                                          'stop_reason': 'cancelled_by_user'})])
        return
    job_state, run_status = MAPPING[result.outcome]
    stop_reason = f'{handler.stop_prefix}_{result.outcome}'
    tool_event = 'TOOL_COMPLETED' if job_state == 'succeeded' else 'TOOL_FAILED'
    store.finish(leased, job_state, run_status, stop_reason, result, usage,
                 [(tool_event, result.event_payload()),
                  ('JOB_TERMINATED', {'status': job_state}),
                  ('RUN_TERMINATED', {'status': run_status,
                                      'stop_reason': stop_reason})])


def run_worker(engine: Engine, discovery: DiscoveryService, audit: AuditService,
               *, owner: str | None = None, once: bool = False,
               poll_seconds: float = 0.2, lease_seconds: int = 30,
               max_jobs: int = 0) -> int:
    store = RunStore(engine)
    handlers = _handlers(discovery, audit)
    owner = owner or 'worker-' + uuid4().hex[:12]
    durable = DurableRunService(engine, discovery, audit)
    browser = BrowserAuditService(engine, discovery, audit, Path(engine.url.database))
    handlers[BrowserJobHandler.name] = BrowserJobHandler(browser)
    qualification = QualificationService(engine, discovery, audit, browser, durable, ContactService(engine, discovery))
    campaigns = CampaignCoordinator(engine, discovery, durable, qualification)
    processed = 0
    instance_id = str(uuid4())
    last_pulse = -10.0
    last_state = None

    def pulse(state):
        nonlocal last_pulse, last_state
        now = time.monotonic()
        if state == last_state and now - last_pulse < 5:
            return
        publish(engine, instance_id, state)
        last_pulse, last_state = now, state

    try:
        pulse('idle')
        while True:
            store.reconcile()
            progressed = campaigns.tick()
            leased = store.lease(owner, lease_seconds)
            if leased is None:
                pulse('idle')
                if once:
                    break
                if not progressed:
                    time.sleep(poll_seconds)
                continue
            pulse('working')
            try:
                _execute(store, handlers, leased)
            except StaleLease:
                # Another worker owns the job now; it will finish or recover it.
                pass
            processed += 1
            if once or (max_jobs and processed >= max_jobs):
                break
    finally:
        publish(engine, instance_id, 'stopped')
    return processed
