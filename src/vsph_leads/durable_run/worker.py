"""Independent worker loop; the API only enqueues, this process executes."""
import time
from uuid import uuid4

from sqlalchemy.engine import Engine

from ..discovery.service import DiscoveryService
from ..http_audit.service import AuditService
from .contracts import BudgetUsage, Checkpoint
from .jobs import AuditJobHandler, JobContext
from .store import LeasedJob, RunStore, StaleLease

MAPPING = {
    'completed': ('succeeded', 'completed', 'audit_completed'),
    'partial': ('succeeded', 'partial', 'audit_partial'),
    'blocked': ('failed', 'failed', 'audit_blocked'),
    'error': ('failed', 'failed', 'audit_error'),
}


def _execute(store: RunStore, handler: AuditJobHandler, leased: LeasedJob) -> None:
    run = store.get_run(leased.run_id)
    if run is None:
        return
    if run.status == 'cancelling':
        store.cancel_leased(leased)
        return
    context = JobContext(job_id=leased.job_id, run_id=leased.run_id,
                         company_id=leased.company_id,
                         website_target=run.config.website_target,
                         fixture=run.config.fixture,
                         request_limit=run.config.request_limit)
    intent = Checkpoint(phase='intent', audit_request_id=leased.job_id)
    try:
        store.save_checkpoint(leased, intent)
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
    done = Checkpoint(phase='result', audit_request_id=leased.job_id,
                      audit_id=result.audit_id, audit_status=result.audit_status)
    try:
        store.save_checkpoint(leased, done)
    except StaleLease:
        return
    usage = BudgetUsage(model_decisions=0, tool_calls=1,
                        http_requests=result.requests_used)
    current = store.get_run(leased.run_id)
    if current is not None and current.status == 'cancelling':
        store.finish(leased, 'cancelled', 'cancelled', 'cancelled_by_user', result, usage,
                     [('TOOL_COMPLETED', {'audit_id': result.audit_id,
                                          'audit_status': result.audit_status}),
                      ('JOB_TERMINATED', {'status': 'cancelled'}),
                      ('RUN_TERMINATED', {'status': 'cancelled',
                                          'stop_reason': 'cancelled_by_user'})])
        return
    job_state, run_status, stop_reason = MAPPING[result.audit_status]
    tool_event = 'TOOL_COMPLETED' if job_state == 'succeeded' else 'TOOL_FAILED'
    store.finish(leased, job_state, run_status, stop_reason, result, usage,
                 [(tool_event, {'audit_id': result.audit_id,
                                'audit_status': result.audit_status}),
                  ('JOB_TERMINATED', {'status': job_state}),
                  ('RUN_TERMINATED', {'status': run_status,
                                      'stop_reason': stop_reason})])


def run_worker(engine: Engine, discovery: DiscoveryService, audit: AuditService,
               *, owner: str | None = None, once: bool = False,
               poll_seconds: float = 0.2, lease_seconds: int = 30,
               max_jobs: int = 0) -> int:
    store = RunStore(engine)
    handler = AuditJobHandler(audit)
    owner = owner or 'worker-' + uuid4().hex[:12]
    processed = 0
    while True:
        store.reconcile()
        leased = store.lease(owner, lease_seconds)
        if leased is None:
            if once:
                break
            time.sleep(poll_seconds)
            continue
        try:
            _execute(store, handler, leased)
        except StaleLease:
            # Another worker owns the job now; it will finish or recover it.
            pass
        processed += 1
        if once or (max_jobs and processed >= max_jobs):
            break
    return processed
