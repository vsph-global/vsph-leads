"""Execute one reserved synthetic effect via accepted provider/audit interfaces.

The existing durable worker must persist the reservation first, verify its lease,
check deadlines/cancellation before and after execution, and atomically persist
this returned state. This module never queues, retries, stores, or starts jobs.
"""
from typing import TYPE_CHECKING

from .evidence import read_pending
from .requests import build_request
from .steps import State, model_result, stop, tool_result

if TYPE_CHECKING:
    from ..provider_settings.adapters import Transport
    from ..http_audit.service import AuditService


def execute_reserved(state: State, transport: 'Transport', audit: 'AuditService') -> State:
    if state.phase == 'model_pending':
        # Even metadata-authorized NativeTransport must never be used here.
        if transport.evidence != 'mocked':
            return stop(state, 'live_inference_denied')
        try:
            request = build_request(state)
        except ValueError:
            return stop(state, 'invalid_request')
        try:
            response = transport.request(request.provider, 'POST', request.path, body=request.body)
        except Exception:
            # No exception text, raw response, credentials or automatic fallback.
            # A missing result after dispatch cannot prove zero usage.
            return stop(state, 'provider_failure')
        return model_result(state, request.action_id, response)
    if state.phase == 'tool_pending':
        try:
            observations = read_pending(audit, state)
        except Exception:
            return stop(state, 'evidence_unavailable')
        return tool_result(state, state.action_id, observations)
    raise ValueError('Only a reserved effect may execute')
