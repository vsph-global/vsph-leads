"""Reusable durable job seam; handlers are deterministic and idempotent on the job ID."""
from dataclasses import dataclass
from typing import Protocol

from ..http_audit.contracts import AuditRequest
from ..http_audit.service import AuditService
from .contracts import (BudgetLimits, Checkpoint, CheckpointValue, ContactCheckpoint,
                        JobResult, JobResultValue, RunConfig, RunConfigValue)


@dataclass(frozen=True)
class JobContext:
    job_id: str
    run_id: str
    config: RunConfigValue


class JobHandler(Protocol):
    """A deterministic handler. Local writes must be idempotent on the job ID."""
    name: str
    stop_prefix: str

    def intent(self, job_id: str) -> CheckpointValue: ...

    def execute(self, context: JobContext, limits: BudgetLimits,
                checkpoint: CheckpointValue) -> JobResultValue: ...

    def checkpoint(self, job_id: str, result: JobResultValue) -> CheckpointValue: ...


class AuditJobHandler:
    """Wraps the accepted synthetic HTTP audit; no network or model call."""
    name = 'synthetic_http_audit_v1'
    stop_prefix = 'audit'

    def __init__(self, audit: AuditService):
        self.audit = audit

    def intent(self, job_id: str) -> Checkpoint:
        return Checkpoint(phase='intent', audit_request_id=job_id)

    def execute(self, context: JobContext, limits: BudgetLimits,
                checkpoint: CheckpointValue) -> JobResult:
        config = context.config
        if not isinstance(config, RunConfig) or not isinstance(checkpoint, Checkpoint):
            raise ValueError('Audit handler received a foreign config or checkpoint')
        if checkpoint.audit_request_id != context.job_id:
            raise ValueError('Checkpoint does not match the leased job')
        result = self.audit.run(config.company_id, AuditRequest(
            request_id=context.job_id, confirmed=True,
            fixture=config.fixture, request_limit=config.request_limit))
        return JobResult(audit_id=result.id, audit_status=result.status,
                         requests_used=result.requests_used,
                         measured_checks=result.measured_checks,
                         intended_checks=result.intended_checks)

    def checkpoint(self, job_id: str, result: JobResultValue) -> Checkpoint:
        if not isinstance(result, JobResult):
            raise ValueError('Audit handler received a foreign result')
        return Checkpoint(phase='result', audit_request_id=job_id,
                          audit_id=result.audit_id, audit_status=result.audit_status)


__all__ = ['AuditJobHandler', 'Checkpoint', 'ContactCheckpoint', 'JobContext', 'JobHandler']
