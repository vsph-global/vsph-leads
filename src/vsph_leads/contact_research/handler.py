"""Durable job handler for the synthetic contact-research fixture."""
from ..durable_run.contracts import (BudgetLimits, CheckpointValue, ContactCheckpoint,
                                     ContactJobResult, ContactRunConfig, JobResultValue)
from ..durable_run.jobs import JobContext
from .contracts import ContactRequest
from .service import ContactService


class ContactJobHandler:
    name = 'synthetic_contact_research_v1'
    stop_prefix = 'contact'

    def __init__(self, contacts: ContactService):
        self.contacts = contacts

    def intent(self, job_id: str) -> ContactCheckpoint:
        return ContactCheckpoint(phase='intent', contact_request_id=job_id)

    def execute(self, context: JobContext, limits: BudgetLimits,
                checkpoint: CheckpointValue) -> ContactJobResult:
        config = context.config
        if not isinstance(config, ContactRunConfig) or not isinstance(checkpoint, ContactCheckpoint):
            raise ValueError('Contact handler received a foreign config or checkpoint')
        if checkpoint.contact_request_id != context.job_id:
            raise ValueError('Checkpoint does not match the leased job')
        result = self.contacts.run(config.company_id, ContactRequest(
            request_id=context.job_id, confirmed=True,
            scenario=config.scenario, page_limit=config.page_limit))
        return ContactJobResult(contact_run_id=result.id, contact_status=result.status,
                                requests_used=result.pages_used,
                                supported_count=result.supported_count,
                                unknown_count=result.unknown_count)

    def checkpoint(self, job_id: str, result: JobResultValue) -> ContactCheckpoint:
        if not isinstance(result, ContactJobResult):
            raise ValueError('Contact handler received a foreign result')
        return ContactCheckpoint(phase='result', contact_request_id=job_id,
                                 contact_run_id=result.contact_run_id,
                                 contact_status=result.contact_status)


__all__ = ['ContactJobHandler']
