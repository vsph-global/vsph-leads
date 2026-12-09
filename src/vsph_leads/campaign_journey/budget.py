"""Pure campaign budget policy. Call under the coordinator's fenced write transaction.

This module neither persists reservations nor dispatches work. Unknown usage retains
its full allocation until reconciled. Attempted usage includes failed requests.
"""
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


Count = Annotated[int, Field(ge=0)]
StageId = Annotated[str, StringConstraints(min_length=1, max_length=160)]


class BudgetExceeded(ValueError):
    pass


class Allowance(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    source_requests: Count = 0
    http_requests: Count = 0
    browser_tasks: Count = 0
    model_decisions: Count = 0
    tool_calls: Count = 0
    contact_requests: Count = 0

    def plus(self, other: Self) -> Self:
        return type(self)(**{k: getattr(self, k) + getattr(other, k) for k in type(self).model_fields})

    def minus(self, other: Self) -> Self:
        if not other.fits(self):
            raise BudgetExceeded('Resource allowance exhausted.')
        return type(self)(**{k: getattr(self, k) - getattr(other, k) for k in type(self).model_fields})

    def fits(self, cap: Self) -> bool:
        return all(getattr(self, k) <= getattr(cap, k) for k in type(self).model_fields)


class Reservation(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
    stage_id: StageId
    candidate_id: StageId | None = None
    allocation: Allowance
    attempted: Allowance | None = None
    confirmed: Allowance | None = None
    ambiguous: Allowance | None = None

    @model_validator(mode='after')
    def valid_usage(self) -> Self:
        values = (self.attempted, self.confirmed, self.ambiguous)
        if all(value is None for value in values):
            return self
        if self.attempted is None or self.confirmed is None or self.ambiguous is None:
            raise ValueError('Reconciliation must specify all usage categories.')
        if not self.attempted.fits(self.allocation) or not self.confirmed.plus(self.ambiguous).fits(self.attempted):
            raise ValueError('Reconciled usage exceeds allocated or attempted resources.')
        return self

    @property
    def charged(self) -> Allowance:
        # A missing terminal result cannot release any capacity.
        return self.allocation if self.attempted is None else self.attempted

    def settle(self, *, attempted: Allowance, confirmed: Allowance, ambiguous: Allowance) -> Self:
        if self.attempted is not None:
            raise ValueError('Settled reservation is immutable.')
        return type(self)(stage_id=self.stage_id, candidate_id=self.candidate_id,
                          allocation=self.allocation, attempted=attempted,
                          confirmed=confirmed, ambiguous=ambiguous)


def remaining(cap: Allowance, ledger: tuple[Reservation, ...]) -> Allowance:
    total = Allowance()
    seen: set[str] = set()
    for record in ledger:
        if record.stage_id in seen:
            raise ValueError('Duplicate stage reservation.')
        seen.add(record.stage_id)
        total = total.plus(record.charged)
    return cap.minus(total)


def reserve(cap: Allowance, per_candidate: Allowance, ledger: tuple[Reservation, ...],
            request: Reservation) -> tuple[Reservation, ...]:
    """Validate and return a new ledger; caller must persist atomically before dispatch."""
    available = remaining(cap, ledger)
    if request.attempted is not None:
        raise ValueError('New reservation must be unsettled.')
    for record in ledger:
        if record.stage_id == request.stage_id:
            if record.candidate_id != request.candidate_id or record.allocation != request.allocation:
                raise ValueError('Stage reservation conflicts with its original allocation.')
            return ledger
    if not request.allocation.fits(available):
        raise BudgetExceeded('Campaign resource allowance exhausted.')
    if request.candidate_id is not None:
        candidate_records = tuple(r for r in ledger if r.candidate_id == request.candidate_id)
        if not request.allocation.fits(remaining(per_candidate, candidate_records)):
            raise BudgetExceeded('Candidate resource allowance exhausted.')
    return (*ledger, request)
