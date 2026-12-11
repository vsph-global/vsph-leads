"""Experimental synthetic scoring arithmetic, not an evidence or authorization seam.

Only a trusted future qualification service may supply validated gate and factor
results. This module must not be exposed directly as a qualification mutation.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Mapping

RUBRIC_VERSION = 'qualification-fixture-v1'
DEFAULT_WEIGHTS = dict(improvement_need=30, service_fit=30, commercial_potential=20,
                       contact_availability=10, evidence_quality=10)


def validate_weights(weights: Mapping[str, int]) -> None:
    if (set(weights) != set(DEFAULT_WEIGHTS)
            or any(type(v) is not int or not 0 <= v <= 100 for v in weights.values())
            or sum(weights.values()) != 100):
        raise ValueError('Exactly five supported integer factor weights totaling 100 are required.')


class Gate(StrEnum):
    IDENTITY = 'identity'
    SERVICE = 'service'
    MATERIAL_ISSUE = 'material_issue'
    EVIDENCE = 'evidence'
    POLICY = 'policy'


class GateStatus(StrEnum):
    PASS = 'pass'
    FAIL = 'fail'
    UNKNOWN = 'unknown'


class Outcome(StrEnum):
    QUALIFIED = 'qualified'
    REJECTED = 'rejected'
    INCONCLUSIVE = 'inconclusive'


class Priority(StrEnum):
    HIGH = 'high'
    REVIEW = 'review'
    LOW = 'low'
    REJECTED = 'rejected'
    INCONCLUSIVE = 'inconclusive'


class Confidence(StrEnum):
    HIGH = 'high'
    MEDIUM = 'medium'
    LOW = 'low'
    UNKNOWN = 'unknown'


@dataclass(frozen=True, slots=True)
class ScoreFactors:
    improvement_need: int | None
    service_fit: int | None
    commercial_potential: int | None
    contact_availability: int | None
    evidence_quality: int | None

    def weighted(self, weights: Mapping[str, int] | None = None) -> tuple[tuple[int | None, int], ...]:
        weights = DEFAULT_WEIGHTS if weights is None else weights
        validate_weights(weights)
        return tuple((getattr(self, name), weights[name]) for name in DEFAULT_WEIGHTS)

    def __post_init__(self) -> None:
        for value, _ in self.weighted():
            if value is not None and (type(value) is not int or not 0 <= value <= 100):
                raise ValueError('Factor must be an integer from 0 to 100 or unknown')


@dataclass(frozen=True, slots=True)
class ScoreResult:
    lower: float
    upper: float
    coverage: int
    outcome: Outcome
    priority: Priority
    rubric_version: str = RUBRIC_VERSION


def calculate(factors: ScoreFactors, gates: Mapping[Gate, GateStatus], *,
              weights: Mapping[str, int] | None = None, rubric_version: str = RUBRIC_VERSION) -> ScoreResult:
    """Fixed denominator; unknown (including unsupported applicability) spans 0–100.

    Integer arithmetic in hundredths precedes display conversion. No rounding
    across thresholds. A failed gate precedes unknown, which precedes scoring.
    This is a priority estimate, never a probability of sale.
    """
    if (set(gates) != set(Gate) or any(not isinstance(key, Gate) for key in gates)
            or any(not isinstance(status, GateStatus) for status in gates.values())):
        raise ValueError('Exactly one typed result for every mandatory gate is required')
    weighted = factors.weighted(weights)
    lower = sum(value * weight for value, weight in weighted if value is not None)
    coverage = sum(weight for value, weight in weighted if value is not None)
    upper = lower + (100 - coverage) * 100
    if GateStatus.FAIL in gates.values():
        outcome, priority = Outcome.REJECTED, Priority.REJECTED
    elif GateStatus.UNKNOWN in gates.values():
        outcome, priority = Outcome.INCONCLUSIVE, Priority.INCONCLUSIVE
    else:
        outcome = Outcome.QUALIFIED
        priority = Priority.HIGH if lower >= 8000 else Priority.LOW if upper < 6000 else Priority.REVIEW
    return ScoreResult(lower / 100, upper / 100, coverage, outcome, priority, rubric_version)


def rank_key(result: ScoreResult, confidence: Confidence, evidence_recency: datetime | None,
             opportunity_id: str) -> tuple[float, int, float, str]:
    """Ascending sort key for qualified opportunities only; unknown recency last."""
    if result.outcome != Outcome.QUALIFIED or not isinstance(confidence, Confidence):
        raise ValueError('Ranking requires a qualified result and typed confidence')
    if not opportunity_id.strip():
        raise ValueError('Stable opportunity identity required')
    if evidence_recency is not None and evidence_recency.utcoffset() is None:
        raise ValueError('Evidence timestamp must be timezone-aware')
    order = (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW, Confidence.UNKNOWN)
    recency = (-(evidence_recency.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()
               if evidence_recency is not None else float('inf'))
    return (-result.lower, order.index(confidence), recency, opportunity_id)
