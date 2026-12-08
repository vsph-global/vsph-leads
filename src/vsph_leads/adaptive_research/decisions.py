"""Feature-local synthetic decision boundary; no dispatch or persistence."""
from dataclasses import dataclass
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError

Id = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')]
Provider = Literal['openai', 'ollama']
MAX_BYTES = 32768


class InvalidDecision(ValueError):
    """Invalid or unauthorized model proposal, without raw response content."""


class PolicyDenied(InvalidDecision):
    """The proposal asks for a tool outside the permitted vocabulary."""


class Proposal(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    schema_version: Literal[1]
    company_id: Id
    evidence_ids: list[Id] = Field(max_length=32)


class Lookup(Proposal):
    kind: Literal['tool']
    tool: Literal['lookup_evidence']


class Assessment(Proposal):
    kind: Literal['assessment']


class Inconclusive(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    schema_version: Literal[1]
    company_id: Id
    kind: Literal['inconclusive']
    reason: Literal['insufficient_evidence', 'unsupported']


Decision = Annotated[Lookup | Assessment | Inconclusive, Field(discriminator='kind')]
DECISION = TypeAdapter(Decision)
CALL_ID = TypeAdapter(Id)


@dataclass(frozen=True)
class Normalized:
    provider: Provider
    proposal: Lookup | Assessment | Inconclusive
    call_id: str | None
    evidence: Literal['mocked'] = 'mocked'


def _require(condition: bool) -> None:
    if not condition:
        raise InvalidDecision('Invalid or unsupported decision')


def _object(value: object) -> dict:
    if not isinstance(value, dict):
        raise InvalidDecision('Expected object')
    return value


def _one(value: object) -> dict:
    if not isinstance(value, list) or len(value) != 1:
        raise InvalidDecision('Expected exactly one decision')
    return _object(value[0])


def _bounded(value: object, depth: int = 0) -> None:
    _require(depth <= 12)
    if isinstance(value, dict):
        _require(len(value) <= 64 and all(isinstance(k, str) for k in value))
        for key, item in value.items():
            _bounded(key, depth+1)
            _bounded(item, depth+1)
    elif isinstance(value, list):
        _require(len(value) <= 64)
        for item in value:
            _bounded(item, depth+1)
    elif isinstance(value, str):
        _require(len(value) <= 16384)
    else:
        _require(value is None or type(value) in (int, float, bool))


def _decode(value: object) -> dict:
    _require(isinstance(value, str))
    def pairs(items):
        result = {}
        for key, item in items:
            _require(key not in result)
            result[key] = item
        return result
    result = _object(json.loads(value, object_pairs_hook=pairs))
    _bounded(result)
    return result


def _tool(name: object, arguments: dict) -> dict:
    if name != 'lookup_evidence':
        raise PolicyDenied('Unapproved tool')
    _require('kind' not in arguments and 'tool' not in arguments)
    return {**arguments, 'kind': 'tool', 'tool': name}


def normalize(provider: Provider, response: object) -> Normalized:
    """Normalize exactly one supported native mock decision; never execute it."""
    try:
        _bounded(response)
        _require(len(json.dumps(response, allow_nan=False).encode()) <= MAX_BYTES)
        data = _object(response)
        call_id = None
        native_tool = False
        _require(not data.get('error'))
        if provider == 'openai':
            _require(data.get('status') == 'completed' and not data.get('incomplete_details'))
            item = _one(data.get('output'))
            if item.get('type') == 'function_call':
                native_tool = True
                call_id = CALL_ID.validate_python(item.get('call_id'), strict=True)
                raw = _tool(item.get('name'), _decode(item.get('arguments')))
            else:
                _require(item.get('type') == 'message')
                part = _one(item.get('content'))
                _require(part.get('type') == 'output_text')
                raw = _decode(part.get('text'))
        elif provider == 'ollama':
            _require(data.get('done') is True and data.get('done_reason') == 'stop')
            message = _object(data.get('message'))
            if message.get('tool_calls'):
                native_tool = True
                _require(message.get('content', '') == '')
                call = _one(message['tool_calls'])
                if 'id' in call:
                    call_id = CALL_ID.validate_python(call['id'], strict=True)
                function = _object(call.get('function'))
                raw = _tool(function.get('name'), _object(function.get('arguments')))
            else:
                _require(message.get('tool_calls', []) == [])
                raw = _decode(message.get('content'))
        else:
            raise InvalidDecision('Unsupported provider')
        _require(type(raw.get('schema_version')) is int)
        proposal = DECISION.validate_python(raw, strict=True)
        _require(isinstance(proposal, Lookup) == native_tool)
        if isinstance(proposal, Proposal):
            _require(len(proposal.evidence_ids) == len(set(proposal.evidence_ids)))
        return Normalized(provider, proposal, call_id)
    except PolicyDenied:
        raise
    except (ValidationError, ValueError, TypeError, RecursionError, OverflowError):
        raise InvalidDecision('Invalid or unsupported decision') from None


def authorize_lookup(proposal: Lookup, company_id: str, scoped_ids: set[str]) -> tuple[str, ...]:
    """Scope must come from authoritative company evidence, not the model."""
    _require(isinstance(proposal, Lookup) and proposal.company_id == company_id)
    ids = tuple(proposal.evidence_ids)
    _require(bool(ids) and set(ids) <= scoped_ids and len(ids) == len(set(ids)))
    return ids


def validate_assessment(proposal: Assessment, company_id: str, scoped_status: dict[str, str], observed: set[str]) -> tuple[str, ...]:
    """Only previously observed, measured findings support this narrow assessment."""
    _require(isinstance(proposal, Assessment) and proposal.company_id == company_id)
    ids = tuple(proposal.evidence_ids)
    _require(len(ids) == len(set(ids)) and all(eid in observed and scoped_status.get(eid) == 'finding' for eid in ids))
    return ids
