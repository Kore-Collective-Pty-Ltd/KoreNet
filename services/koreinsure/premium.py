"""KoreInsure premium & reserve engine — real actuarial arithmetic (exact Decimal).

Genuine underwriting math, no placeholders:

  * ``parse_rate`` — a base rate as a fraction of the sum insured (0 < rate <= 1),
    e.g. 0.015 == 1.5% of sum insured.
  * ``parse_factor`` — a strictly-positive multiplicative rating factor.
  * ``compute_premium`` — gross premium = sum_insured × base_rate × Πfactors,
    quantized to the currency's minor units (ROUND_HALF_UP), floored at an
    optional minimum premium.
  * ``unearned_premium`` — pro-rata (365ths) Unearned Premium Reserve for the
    remaining days of cover: premium × remaining_days / total_days.
  * ``earned_premium`` — the complement (premium − UPR).
  * ``loss_ratio`` — incurred_losses / earned_premium, exact Decimal.

All money stays exact ``Money``; rates/factors/ratios are exact ``Decimal``.
No float ever touches premium or reserve arithmetic.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Optional, Sequence

from money import Money

__all__ = [
    "PremiumError",
    "parse_rate",
    "parse_factor",
    "compute_premium",
    "unearned_premium",
    "earned_premium",
    "loss_ratio",
]

_PRECISION = 28


class PremiumError(Exception):
    """Raised on any invalid premium or reserve computation (fail-closed)."""


def _decimal(value: "str | int | Decimal", label: str) -> Decimal:
    if isinstance(value, float):
        raise PremiumError(f"{label} must not be a float (precision loss)")
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise PremiumError(f"invalid {label}: {value!r}") from exc
    if d != d:  # NaN
        raise PremiumError(f"{label} is NaN")
    return d


def parse_rate(value: "str | int | Decimal") -> Decimal:
    """Base rate as a fraction of sum insured, in (0, 1]."""
    r = _decimal(value, "rate")
    if r <= 0 or r > 1:
        raise PremiumError("base rate must be a fraction in (0, 1]")
    return r


def parse_factor(value: "str | int | Decimal") -> Decimal:
    """A strictly-positive multiplicative rating factor."""
    f = _decimal(value, "factor")
    if f <= 0:
        raise PremiumError("rating factor must be strictly positive")
    return f


def compute_premium(
    *,
    sum_insured: Money,
    base_rate: "str | int | Decimal",
    factors: Sequence["str | int | Decimal"] = (),
    minimum_premium: Optional[Money] = None,
) -> Money:
    """Gross premium = sum_insured × base_rate × Πfactors (>= minimum_premium)."""
    if not isinstance(sum_insured, Money) or not sum_insured.is_positive:
        raise PremiumError("sum_insured must be a positive Money")
    rate = parse_rate(base_rate)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        raw = sum_insured.amount * rate
        for f in factors:
            raw = raw * parse_factor(f)
    quantum = Decimal(1).scaleb(-sum_insured.minor_units)
    premium = Money(raw.quantize(quantum, rounding=ROUND_HALF_UP), sum_insured.currency)
    if minimum_premium is not None:
        if (
            not isinstance(minimum_premium, Money)
            or minimum_premium.currency != sum_insured.currency
        ):
            raise PremiumError(
                "minimum_premium must be Money in the sum-insured currency"
            )
        if premium < minimum_premium:
            return minimum_premium
    return premium


def _span_days(effective: date, expiry: date) -> int:
    if expiry <= effective:
        raise PremiumError("expiry date must be after effective date")
    return (expiry - effective).days


def unearned_premium(
    *, premium: Money, effective: date, expiry: date, as_of: date
) -> Money:
    """Pro-rata Unearned Premium Reserve for cover remaining after ``as_of``."""
    if not isinstance(premium, Money) or premium.is_negative:
        raise PremiumError("premium must be a non-negative Money")
    total = _span_days(effective, expiry)
    if as_of <= effective:
        return premium
    if as_of >= expiry:
        return Money.zero(premium.currency)
    remaining = (expiry - as_of).days
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        raw = premium.amount * Decimal(remaining) / Decimal(total)
    quantum = Decimal(1).scaleb(-premium.minor_units)
    return Money(raw.quantize(quantum, rounding=ROUND_HALF_UP), premium.currency)


def earned_premium(
    *, premium: Money, effective: date, expiry: date, as_of: date
) -> Money:
    """Earned premium = premium − unearned premium."""
    upr = unearned_premium(
        premium=premium, effective=effective, expiry=expiry, as_of=as_of
    )
    return premium - upr


def loss_ratio(incurred_losses: Money, earned: Money) -> Decimal:
    """incurred_losses / earned_premium, exact Decimal (0 earned ⇒ 0)."""
    if not isinstance(incurred_losses, Money) or not isinstance(earned, Money):
        raise PremiumError("incurred_losses and earned must be Money")
    if incurred_losses.currency != earned.currency:
        raise PremiumError("currency mismatch")
    if earned.amount == 0:
        return Decimal(0)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        ratio = incurred_losses.amount / earned.amount
    return ratio.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
