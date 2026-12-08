"""Reusable durable job seam; only the deterministic synthetic audit is registered."""
from dataclasses import dataclass
from typing import Protocol

from ..http_audit.checks import Fixture
from ..http_audit.contracts import AuditRequest
from ..http_audit.service import AuditService
from .contracts import AuditOutcome, BudgetLimits, Checkpoint, JobResult


@dataclass(frozen=True)
class JobContext:
    job_id: str
    run_id: str
    company_id: str
    website_target: str
    fixture: Fixture
    request_limit: int


class JobHandler(Protocol):
    """A deterministic handler. Local writes must be idempotent on the job ID."""
    name: str

    def execute(self, context: JobContext, limits: BudgetLimits,
                checkpoint: Checkpoint) -> JobResult: ...


class AuditJobHandler:
    """Wraps the accepted synthetic HTTP audit; no network or model call."""
    name = 'synthetic_http_audit_v1'

    def __init__(self, audit: AuditService):
        self.audit = audit

    def execute(self, context: JobContext, limits: BudgetLimits,
                checkpoint: Checkpoint) -> JobResult:
        if checkpoint.audit_request_id != context.job_id:
            raise ValueError('Checkpoint does not match the leased job')
        result = self.audit.run(context.company_id, AuditRequest(
            request_id=context.job_id, confirmed=True,
            fixture=context.fixture, request_limit=context.request_limit))
        outcome: AuditOutcome = result.status
        return JobResult(audit_id=result.id, audit_status=outcome,
                         requests_used=result.requests_used,
                         measured_checks=result.measured_checks,
                         intended_checks=result.intended_checks)
