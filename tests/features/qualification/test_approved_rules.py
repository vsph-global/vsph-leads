from copy import deepcopy

import pytest

from vsph_leads.qualification.rules import digest_content, validate_rule_content
from vsph_leads.qualification.scoring import DEFAULT_WEIGHTS, Gate, GateStatus, ScoreFactors, calculate


def test_approved_weights_change_score_without_changing_gate_policy():
    factors = ScoreFactors(90, 80, None, 60, 70)
    gates = {gate: GateStatus.PASS for gate in Gate}
    weights = dict(DEFAULT_WEIGHTS, improvement_need=10, service_fit=50)
    a = calculate(factors, gates)
    b = calculate(factors, gates, weights=weights, rubric_version='approved-v2')
    assert (a.lower, a.upper, a.coverage) == (64, 84, 80)
    assert (b.lower, b.upper, b.coverage) == (62, 82, 80)
    assert b.rubric_version == 'approved-v2'
    gates[Gate.POLICY] = GateStatus.FAIL
    assert calculate(factors, gates, weights=weights).outcome.value == 'rejected'


@pytest.mark.parametrize('change', [
    {'improvement_need': True}, {'improvement_need': 31},
    {'unknown': 0}, {'improvement_need': -1}, {'improvement_need': 30.0},
])
def test_invalid_weight_sets_fail_closed(change):
    content = {'rubric_version': 'approved-v2', 'weights': dict(DEFAULT_WEIGHTS, **change)}
    with pytest.raises(ValueError):
        validate_rule_content(content, 'v1')


def test_schema_and_digest():
    content = {'rubric_version': 'approved-v2', 'weights': dict(DEFAULT_WEIGHTS)}
    validate_rule_content(content, 'v1')
    with pytest.raises(ValueError):
        validate_rule_content(content, 'unknown')
    changed = deepcopy(content)
    changed['weights'].update(improvement_need=20, service_fit=40)
    assert digest_content(content) != digest_content(changed)
