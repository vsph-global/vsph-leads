"""Read the accepted audit service contract; no fetches, writes, or new store."""
from typing import TYPE_CHECKING

from .steps import Evidence, State

if TYPE_CHECKING:
    from ..http_audit.service import AuditService
    from ..http_audit.contracts import ObservationRead


def _project(observation: 'ObservationRead') -> Evidence:
    return Evidence(observation.company_id, observation.audit_id, observation.evidence_id,
                    observation.status, observation.coverage, observation.check_id, observation.source_url,
                    observation.excerpt, observation.limitation,
                    observation.captured_at if isinstance(observation.captured_at, str) else observation.captured_at.isoformat())


def scope_for_audit(audit: 'AuditService', company_id: str, audit_id: str, *, exact: bool = False) -> tuple[Evidence, ...]:
    """Select stored evidence; campaign ownership permits an exact historical read."""
    if exact:
        from ..http_audit.service import eligibility
        company = audit.discovery.get(company_id)
        target = eligibility(company) if company is not None else None
        if target is None or target.status != 'supported_fixture':
            raise ValueError('Synthetic fixture eligibility required')
        selected = audit.get_audit(company_id, audit_id)
        if selected.website_target != target.target:
            raise ValueError('Stored audit target mismatch')
    else:
        page = audit.history(company_id, limit=20, offset=0)
        if page.eligibility.status != 'supported_fixture':
            raise ValueError('Synthetic fixture eligibility required')
        matches = [item for item in page.items if item.id == audit_id and item.company_id == company_id]
        if len(matches) != 1:
            raise LookupError('Audit is not in the bounded eligible history')
        selected = matches[0]
    scope = tuple(_project(item) for item in selected.observations)
    if (len(scope) > 32 or len({item.evidence_id for item in scope}) != len(scope)
            or any((item.company_id, item.audit_id) != (company_id, audit_id) for item in scope)):
        raise ValueError('Stored audit scope mismatch')
    return scope


def read_pending(audit: 'AuditService', state: State) -> tuple[Evidence, ...]:
    if state.phase != 'tool_pending' or not state.pending:
        raise ValueError('Persist tool intent before retrieval')
    scoped = {item.evidence_id: item for item in state.scope}
    if len(set(state.pending)) != len(state.pending) or not set(state.pending) <= scoped.keys():
        raise ValueError('Tool scope denied')
    results = []
    for evidence_id in state.pending:
        expected = scoped[evidence_id]
        result = _project(audit.get_evidence(state.company_id, expected.audit_id, evidence_id))
        if result != expected:
            raise ValueError('Stored evidence changed or scope mismatched')
        results.append(result)
    return tuple(results)
