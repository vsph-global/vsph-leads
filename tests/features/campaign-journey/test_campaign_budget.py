import pytest
from pydantic import ValidationError

from vsph_leads.campaign_journey.budget import (
    Allowance, BudgetExceeded, Reservation, remaining, reserve,
)


def test_active_reservations_count_against_entire_campaign():
    cap = Allowance(http_requests=10)
    per_candidate = Allowance(http_requests=8)
    first = Reservation(stage_id='a:http', candidate_id='a', allocation=Allowance(http_requests=8))
    ledger = reserve(cap, per_candidate, (), first)
    assert remaining(cap, ledger).http_requests == 2
    second = Reservation(stage_id='b:http', candidate_id='b', allocation=Allowance(http_requests=3))
    with pytest.raises(BudgetExceeded):
        reserve(cap, per_candidate, ledger, second)


def test_reconciliation_only_releases_known_unused_capacity():
    cap = Allowance(http_requests=10)
    record = Reservation(stage_id='a:http', candidate_id='a', allocation=Allowance(http_requests=8))
    assert remaining(cap, (record,)).http_requests == 2
    settled = record.settle(attempted=Allowance(http_requests=5), confirmed=Allowance(http_requests=3), ambiguous=Allowance(http_requests=2))
    assert remaining(cap, (settled,)).http_requests == 5
    with pytest.raises(ValueError):
        record.settle(attempted=Allowance(http_requests=8), confirmed=Allowance(http_requests=7), ambiguous=Allowance(http_requests=2))
    with pytest.raises(ValueError):
        settled.settle(attempted=Allowance(), confirmed=Allowance(), ambiguous=Allowance())


def test_same_stage_retry_is_idempotent_but_changed_allocation_is_denied():
    cap = Allowance(model_decisions=4)
    record = Reservation(stage_id='a:adaptive', candidate_id='a', allocation=Allowance(model_decisions=3))
    ledger = reserve(cap, cap, (), record)
    assert reserve(cap, cap, ledger, record) == ledger
    with pytest.raises(ValueError):
        reserve(cap, cap, ledger, Reservation(stage_id='a:adaptive', candidate_id='a', allocation=Allowance(model_decisions=4)))


def test_per_candidate_limit_applies_across_stages():
    cap = Allowance(tool_calls=10)
    per_candidate = Allowance(tool_calls=2)
    http = Reservation(stage_id='a:http', candidate_id='a', allocation=Allowance(tool_calls=1))
    ledger = reserve(cap, per_candidate, (), http)
    contact = Reservation(stage_id='a:contact', candidate_id='a', allocation=Allowance(tool_calls=2))
    with pytest.raises(BudgetExceeded):
        reserve(cap, per_candidate, ledger, contact)
    other = Reservation(stage_id='b:contact', candidate_id='b', allocation=Allowance(tool_calls=2))
    assert remaining(cap, reserve(cap, per_candidate, ledger, other)).tool_calls == 7


def test_zero_budgets_and_invalid_usage_fail_closed():
    with pytest.raises(ValidationError):
        Allowance(http_requests=-1)
    with pytest.raises(ValidationError):
        Allowance(http_requests=True)
    with pytest.raises(BudgetExceeded):
        reserve(Allowance(), Allowance(), (), Reservation(stage_id='source', allocation=Allowance(source_requests=1)))
    with pytest.raises(ValidationError):
        Reservation(stage_id='a', allocation=Allowance(http_requests=1), confirmed=Allowance(http_requests=1))


def test_failed_attempts_still_consume_budget_and_recovery_keeps_pending_allocation():
    cap = Allowance(source_requests=2, http_requests=8)
    source = Reservation(stage_id='source', allocation=Allowance(source_requests=1))
    source = source.settle(attempted=Allowance(source_requests=1), confirmed=Allowance(), ambiguous=Allowance())
    child = Reservation(stage_id='a:http', candidate_id='a', allocation=Allowance(http_requests=8))
    ledger = reserve(cap, cap, (source,), child)
    recovered = tuple(Reservation.model_validate_json(r.model_dump_json()) for r in ledger)
    assert remaining(cap, recovered) == Allowance(source_requests=1)
    assert reserve(cap, cap, recovered, child) == recovered
    with pytest.raises(BudgetExceeded):
        reserve(cap, cap, recovered, Reservation(stage_id='b:http', candidate_id='b', allocation=Allowance(http_requests=1)))


def test_duplicate_persisted_stage_is_rejected():
    cap = Allowance(browser_tasks=2)
    record = Reservation(stage_id='a:browser', candidate_id='a', allocation=Allowance(browser_tasks=1))
    with pytest.raises(ValueError, match='Duplicate'):
        remaining(cap, (record, record))
