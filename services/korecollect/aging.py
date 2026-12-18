"""KoreCollect aging & dunning math — real, exact-decimal, deterministic.

Pure functions, no I/O. Aging classifies an overdue balance into standard
receivable buckets by days-past-due (DPD); dunning maps DPD to an escalation
stage; payment-plan scheduling splits a principal into equal instalments with
the rounding remainder carried onto the FINAL instalment so the schedule sums
back to the principal exactly (no cent is created or lost).

Nothing here moves value — it only classifies and schedules.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List

from money import Money

__all__ = [
    "AgingError",
    "CURRENT",
    "BUCKET_1_30",
    "BUCKET_31_60",
    "BUCKET_61_90",
    "BUCKET_90_PLUS",
    "STAGE_NONE",
    "STAGE_REMINDER",
    "STAGE_FIRST_NOTICE",
    "STAGE_SECOND_NOTICE",
    "STAGE_FINAL_DEMAND",
    "aging_bucket",
    "dunning_stage",
    "next_dunning_stage",
    "installment_schedule",
]

CURRENT = "CURRENT"
BUCKET_1_30 = "1_30"
BUCKET_31_60 = "31_60"
BUCKET_61_90 = "61_90"
BUCKET_90_PLUS = "90_PLUS"

STAGE_NONE = "NONE"
STAGE_REMINDER = "REMINDER"
STAGE_FIRST_NOTICE = "FIRST_NOTICE"
STAGE_SECOND_NOTICE = "SECOND_NOTICE"
STAGE_FINAL_DEMAND = "FINAL_DEMAND"

# Ordered escalation ladder (index = severity).
_STAGE_LADDER = [
    STAGE_NONE,
    STAGE_REMINDER,
    STAGE_FIRST_NOTICE,
    STAGE_SECOND_NOTICE,
    STAGE_FINAL_DEMAND,
]


class AgingError(Exception):
    """Raised on any invalid aging/dunning/schedule input (fail-closed)."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise AgingError(msg)


def aging_bucket(days_past_due: int) -> str:
    """Classify a balance by days-past-due into a standard aging bucket."""
    _require(isinstance(days_past_due, int), "days_past_due must be int")
    if days_past_due <= 0:
        return CURRENT
    if days_past_due <= 30:
        return BUCKET_1_30
    if days_past_due <= 60:
        return BUCKET_31_60
    if days_past_due <= 90:
        return BUCKET_61_90
    return BUCKET_90_PLUS


def dunning_stage(days_past_due: int) -> str:
    """Map days-past-due to a dunning escalation stage."""
    _require(isinstance(days_past_due, int), "days_past_due must be int")
    if days_past_due <= 0:
        return STAGE_NONE
    if days_past_due <= 15:
        return STAGE_REMINDER
    if days_past_due <= 30:
        return STAGE_FIRST_NOTICE
    if days_past_due <= 60:
        return STAGE_SECOND_NOTICE
    return STAGE_FINAL_DEMAND


def next_dunning_stage(current_stage: str) -> str:
    """The next stage up the escalation ladder; FINAL_DEMAND is terminal."""
    _require(current_stage in _STAGE_LADDER, f"unknown stage: {current_stage!r}")
    idx = _STAGE_LADDER.index(current_stage)
    if idx >= len(_STAGE_LADDER) - 1:
        return STAGE_FINAL_DEMAND
    return _STAGE_LADDER[idx + 1]


def installment_schedule(principal: Money, count: int) -> List[Money]:
    """Split ``principal`` into ``count`` equal instalments (exact).

    Each instalment is the principal divided by count, rounded to the currency
    scale; the rounding remainder is carried onto the FINAL instalment so the
    schedule sums back to the principal exactly.
    """
    _require(isinstance(principal, Money), "principal must be Money")
    _require(principal.is_positive, "principal must be positive")
    _require(isinstance(count, int) and count >= 1, "count must be a positive int")
    quantum = Decimal(1).scaleb(-principal.minor_units)
    base = (principal.amount / Decimal(count)).quantize(quantum, rounding=ROUND_HALF_UP)
    schedule = [Money(base, principal.currency) for _ in range(count - 1)]
    allocated = base * Decimal(count - 1)
    final = Money(principal.amount - allocated, principal.currency)
    _require(not final.is_negative, "instalment count too large for principal")
    schedule.append(final)
    return schedule


def schedule_to_dicts(schedule: List[Money]) -> List[Dict[str, Any]]:
    return [m.to_dict() for m in schedule]
