"""KoreCollateral haircut & margin engine — real CSA math (exact Decimal).

Genuine collateral-management arithmetic, no placeholders:

  * ``parse_haircut`` accepts a haircut as a fraction in [0, 1) (e.g. 0.02 = 2%).
  * ``apply_haircut`` computes post-haircut collateral value =
    market_value × (1 − haircut), quantized DOWN to the currency's minor units —
    collateral is always valued conservatively (never rounded up).
  * ``margin_status`` implements the standard CSA variation-margin calculation:
    credit_support_amount = max(exposure − threshold, 0); shortfall =
    credit_support_amount − posted_collateral; a margin call is raised only when
    the rounded shortfall is at least the Minimum Transfer Amount (MTA).
  * ``coverage_ratio`` = posted_collateral / exposure (0 exposure ⇒ fully covered).

All money stays exact ``Money``; ratios are exact ``Decimal``. No float.
"""

from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any, Dict

from money import Money

__all__ = [
    "HaircutError",
    "parse_haircut",
    "apply_haircut",
    "margin_status",
    "coverage_ratio",
]

_RATIO_PRECISION = 28


class HaircutError(Exception):
    """Raised on any invalid haircut or margin computation (fail-closed)."""


def parse_haircut(value: "str | int | Decimal") -> Decimal:
    """Parse a haircut fraction in [0, 1). 0.02 == a 2% haircut."""
    if isinstance(value, float):
        raise HaircutError("refusing to parse a haircut from float (precision loss)")
    try:
        h = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise HaircutError(f"invalid haircut: {value!r}") from exc
    if h != h:  # NaN
        raise HaircutError("haircut is NaN")
    if h < 0 or h >= 1:
        raise HaircutError("haircut must be a fraction in [0, 1)")
    return h


def apply_haircut(market_value: Money, haircut: "str | int | Decimal") -> Money:
    """Post-haircut collateral value = market_value × (1 − haircut), rounded DOWN."""
    if not isinstance(market_value, Money):
        raise HaircutError("market_value must be Money")
    if market_value.is_negative:
        raise HaircutError("market_value must be non-negative")
    h = parse_haircut(haircut)
    with localcontext() as ctx:
        ctx.prec = _RATIO_PRECISION
        raw = market_value.amount * (Decimal(1) - h)
    quantum = Decimal(1).scaleb(-market_value.minor_units)
    return Money(raw.quantize(quantum, rounding=ROUND_DOWN), market_value.currency)


def margin_status(
    *, exposure: Money, posted_collateral: Money, threshold: Money, mta: Money
) -> Dict[str, Any]:
    """Standard CSA variation-margin computation. All legs share one currency."""
    for label, m in (
        ("exposure", exposure),
        ("posted_collateral", posted_collateral),
        ("threshold", threshold),
        ("mta", mta),
    ):
        if not isinstance(m, Money):
            raise HaircutError(f"{label} must be Money")
    cur = exposure.currency
    for label, m in (
        ("posted_collateral", posted_collateral),
        ("threshold", threshold),
        ("mta", mta),
    ):
        if m.currency != cur:
            raise HaircutError(f"{label} currency {m.currency} != exposure {cur}")
    if threshold.is_negative or mta.is_negative:
        raise HaircutError("threshold and mta must be non-negative")

    zero = Money.zero(cur)
    credit_support = exposure - threshold
    if credit_support.is_negative:
        credit_support = zero
    shortfall = credit_support - posted_collateral
    if shortfall.is_negative:
        shortfall = zero
    call_amount = shortfall if shortfall >= mta and shortfall.is_positive else zero
    return {
        "creditSupportAmount": credit_support.to_dict(),
        "shortfall": shortfall.to_dict(),
        "callAmount": call_amount.to_dict(),
        "callRequired": call_amount.is_positive,
        "covered": not shortfall.is_positive,
    }


def coverage_ratio(exposure: Money, posted_collateral: Money) -> Decimal:
    """posted_collateral / exposure, exact Decimal. Zero exposure ⇒ 1 (covered)."""
    if not isinstance(exposure, Money) or not isinstance(posted_collateral, Money):
        raise HaircutError("exposure and posted_collateral must be Money")
    if posted_collateral.currency != exposure.currency:
        raise HaircutError("currency mismatch")
    if exposure.amount == 0:
        return Decimal(1)
    with localcontext() as ctx:
        ctx.prec = _RATIO_PRECISION
        ratio = posted_collateral.amount / exposure.amount
    return ratio.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
