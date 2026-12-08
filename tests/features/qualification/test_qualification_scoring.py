from datetime import datetime, timezone

import pytest

from vsph_leads.qualification.scoring import (
    Confidence, Gate, GateStatus, Outcome, Priority, ScoreFactors,
    calculate, rank_key,
)


def passing():
    return {gate: GateStatus.PASS for gate in Gate}


def test_unknown_factors_preserve_bounds():
    result = calculate(ScoreFactors(80, 90, None, None, 70), passing())
    assert (result.lower, result.upper, result.coverage) == (58, 88, 70)
    assert result.outcome == Outcome.QUALIFIED
    assert result.priority == Priority.REVIEW


@pytest.mark.parametrize('value,band', [(0, Priority.LOW), (59, Priority.LOW),
                                        (60, Priority.REVIEW), (79, Priority.REVIEW),
                                        (80, Priority.HIGH), (100, Priority.HIGH)])
def test_known_score_and_thresholds(value, band):
    result = calculate(ScoreFactors(*([value] * 5)), passing())
    assert result.lower == result.upper == value
    assert result.coverage == 100
    assert result.priority == band


def test_unknown_identity_blocks_high_score():
    gates = passing()
    gates[Gate.IDENTITY] = GateStatus.UNKNOWN
    result = calculate(ScoreFactors(100, 100, 100, 100, 100), gates)
    assert result.outcome == Outcome.INCONCLUSIVE
    assert result.priority == Priority.INCONCLUSIVE


def test_known_failed_policy_takes_precedence_over_unknown_identity():
    gates = passing()
    gates[Gate.IDENTITY] = GateStatus.UNKNOWN
    gates[Gate.POLICY] = GateStatus.FAIL
    result = calculate(ScoreFactors(100, 100, 100, 100, 100), gates)
    assert result.outcome == Outcome.REJECTED
    assert result.priority == Priority.REJECTED


def test_missing_gate_fails_closed():
    gates = passing()
    del gates[Gate.EVIDENCE]
    with pytest.raises(ValueError):
        calculate(ScoreFactors(None, None, None, None, None), gates)


def test_missing_contact_alone_does_not_reject():
    result = calculate(ScoreFactors(100, 100, 100, None, 100), passing())
    assert (result.lower, result.upper) == (90, 100)
    assert result.outcome == Outcome.QUALIFIED


def test_all_unknown():
    gates = dict.fromkeys(Gate, GateStatus.UNKNOWN)
    result = calculate(ScoreFactors(None, None, None, None, None), gates)
    assert (result.lower, result.upper, result.coverage) == (0, 100, 0)
    assert result.outcome == Outcome.INCONCLUSIVE


@pytest.mark.parametrize('value', [-1, 101, True, 1.5, '100'])
def test_invalid_factor(value):
    with pytest.raises(ValueError):
        ScoreFactors(value, None, None, None, None)


def test_exact_fractional_scores_not_rounded_across_threshold():
    result = calculate(ScoreFactors(79, 80, 80, 80, 80), passing())
    assert result.lower == result.upper == 79.7
    assert result.priority == Priority.REVIEW


def test_conservative_rank_and_stable_ties():
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    older = datetime(2026, 12, 7, tzinfo=timezone.utc)
    supported = calculate(ScoreFactors(80, 80, 80, 80, 80), passing())
    optimistic = calculate(ScoreFactors(100, 100, None, None, 100), passing())
    assert rank_key(supported, Confidence.LOW, older, 'z') < rank_key(optimistic, Confidence.HIGH, now, 'a')
    assert rank_key(supported, Confidence.HIGH, older, 'z') < rank_key(supported, Confidence.MEDIUM, now, 'a')
    assert rank_key(supported, Confidence.HIGH, now, 'z') < rank_key(supported, Confidence.HIGH, older, 'a')
    assert rank_key(supported, Confidence.HIGH, now, 'a') < rank_key(supported, Confidence.HIGH, now, 'b')
