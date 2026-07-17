"""KoreLimit exposure math — real, exact-decimal credit/exposure calculations.

Pure functions, no I/O. Utilisation and breach classification use exact
``Decimal`` arithmetic (no float). A limit has a hard cap (``limit``) and a soft
threshold expressed as a percentage of the cap. Exposure is classified as:

  * OK            — utilisation below the soft threshold.
  * SOFT_BREACH   — utilisation at/above the soft threshold but at/under the cap.
  * HARD_BREACH   — utilisation above the hard cap.

A drawdown request is evaluated against the *projected* exposure and yields a
decision (APPROVE / APPROVE_WITH_WARNING / DECLINE). A hard-enforced limit
DECLINES anything that would breach the cap; a soft (advisory) limit warns but
never declines. Nothing here moves value — it only classifies.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict

from money import Money

__all__ = [
    "LimitError",
    "OK",
    "SOFT_BREACH",
    "HARD_BREACH",
    "APPROVE",
    "APPROVE_WITH_WARNING",
    "DECLINE",
    "soft_amount",
    "utilization_pct",
    "available",
    "classify_exposure",
    "evaluate_drawdown",
]

OK = "OK"
SOFT_BREACH = "SOFT_BREACH"
HARD_BREACH = "HARD_BREACH"

APPROVE = "APPROVE"
APPROVE_WITH_WARNING = "APPROVE_WITH_WARNING"
DECLINE = "DECLINE"

_PCT_QUANTUM = Decimal("0.0001")


class LimitError(Exception):
    """Raised on any invalid limit/exposure input (fail-closed)."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise LimitError(msg)


def _check_pct(soft_pct: Decimal) -> Decimal:
    if not isinstance(soft_pct, Decimal):
        raise LimitError("soft_pct must be Decimal")
    if soft_pct < 0 or soft_pct > 100:
        raise LimitError("soft_pct must be within [0, 100]")
    return soft_pct


def soft_amount(limit: Money, soft_pct: Decimal) -> Money:
    """The soft-threshold amount = limit * soft_pct / 100 (exact, floored to scale)."""
    _require(isinstance(limit, Money), "limit must be Money")
    _require(limit.is_positive, "limit must be positive")
    _check_pct(soft_pct)
    raw = (limit.amount * soft_pct) / Decimal(100)
    quantum = Decimal(1).scaleb(-limit.minor_units)
    return Money(raw.quantize(quantum, rounding=ROUND_HALF_UP), limit.currency)


def utilization_pct(used: Money, limit: Money) -> Decimal:
    """Utilisation as a percentage of the hard cap (exact, 4 dp)."""
    _require(isinstance(used, Money) and isinstance(limit, Money), "used/limit Money")
    _require(used.currency == limit.currency, "currency mismatch")
    _require(limit.is_positive, "limit must be positive")
    return ((used.amount / limit.amount) * Decimal(100)).quantize(
        _PCT_QUANTUM, rounding=ROUND_HALF_UP
    )


def available(limit: Money, used: Money) -> Money:
    """Headroom = limit - used (may be negative when over the cap)."""
    _require(isinstance(used, Money) and isinstance(limit, Money), "used/limit Money")
    _require(used.currency == limit.currency, "currency mismatch")
    return limit.subtract(used)


def classify_exposure(used: Money, limit: Money, soft_pct: Decimal) -> str:
    """Classify current exposure as OK / SOFT_BREACH / HARD_BREACH."""
    _require(isinstance(used, Money) and isinstance(limit, Money), "used/limit Money")
    _require(used.currency == limit.currency, "currency mismatch")
    _require(limit.is_positive, "limit must be positive")
    if used > limit:
        return HARD_BREACH
    if used >= soft_amount(limit, soft_pct):
        return SOFT_BREACH
    return OK


def evaluate_drawdown(
    current_used: Money,
    requested: Money,
    limit: Money,
    soft_pct: Decimal,
    hard_enforced: bool,
) -> Dict[str, Any]:
    """Evaluate a drawdown request against projected exposure.

    Returns a decision plus the projected exposure snapshot. A hard-enforced
    limit DECLINES a projected hard breach; a soft limit only warns.
    """
    _require(isinstance(requested, Money), "requested must be Money")
    _require(not requested.is_negative, "requested must be non-negative")
    _require(
        current_used.currency == requested.currency == limit.currency,
        "currency mismatch",
    )
    projected = current_used.add(requested)
    status = classify_exposure(projected, limit, soft_pct)
    if status == OK:
        decision = APPROVE
    elif status == SOFT_BREACH:
        decision = APPROVE_WITH_WARNING
    else:  # HARD_BREACH
        decision = DECLINE if hard_enforced else APPROVE_WITH_WARNING
    return {
        "decision": decision,
        "status": status,
        "projectedUsed": projected.to_dict(),
        "utilizationPct": str(utilization_pct(projected, limit)),
        "available": available(limit, projected).to_dict(),
    }
