"""KoreFees calculation engine — real, deterministic, exact-decimal fee math.

Pure functions, no I/O. Money-returning functions quantize to the currency's ISO
4217 minor-unit scale with ROUND_HALF_UP at the boundary. Malformed input FAILS
CLOSED (``FeeError``). No float ever touches a monetary value.

Implemented:
  * ``flat_fee``       — a fixed fee (identity with validation).
  * ``percentage_fee`` — ``base x rate`` optionally clamped to a min / max cap.
  * ``tiered_fee``     — MARGINAL (progressive) tiering: each band's rate applies
    only to the portion of the base that falls within that band, exactly like a
    progressive tax schedule.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import List, Optional, Tuple

from money import CURRENCY_MINOR_UNITS, Money

__all__ = ["FeeError", "flat_fee", "percentage_fee", "tiered_fee"]

_PREC = 40


class FeeError(Exception):
    """Raised on any invalid fee input (fail-closed)."""


def _dec(value: "str | int | Decimal", what: str) -> Decimal:
    if isinstance(value, float):
        raise FeeError(f"{what} must not be float (precision loss)")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise FeeError(f"invalid {what}: {value!r}") from exc


def _to_money(amount: Decimal, currency: str) -> Money:
    cur = currency.upper()
    if cur not in CURRENCY_MINOR_UNITS:
        raise FeeError(f"unsupported currency: {currency!r}")
    quantum = Decimal(1).scaleb(-CURRENCY_MINOR_UNITS[cur])
    return Money(amount.quantize(quantum, rounding=ROUND_HALF_UP), cur)


def flat_fee(amount: Money) -> Money:
    """A fixed fee. Must be non-negative Money."""
    if not isinstance(amount, Money):
        raise FeeError("amount must be Money")
    if amount.is_negative:
        raise FeeError("flat fee must be non-negative")
    return amount


def percentage_fee(
    base: Money,
    rate: "str | int | Decimal",
    minimum: Optional[Money] = None,
    maximum: Optional[Money] = None,
) -> Money:
    """``base x rate`` fee, optionally clamped to a minimum and/or maximum cap."""
    if not isinstance(base, Money):
        raise FeeError("base must be Money")
    if base.is_negative:
        raise FeeError("base must be non-negative")
    r = _dec(rate, "rate")
    if r < 0:
        raise FeeError("rate must be non-negative")
    for cap, name in ((minimum, "minimum"), (maximum, "maximum")):
        if cap is not None:
            if not isinstance(cap, Money):
                raise FeeError(f"{name} must be Money")
            if cap.currency != base.currency:
                raise FeeError(f"{name} currency must match base currency")
            if cap.is_negative:
                raise FeeError(f"{name} must be non-negative")
    if minimum is not None and maximum is not None and minimum > maximum:
        raise FeeError("minimum cannot exceed maximum")
    with localcontext() as ctx:
        ctx.prec = _PREC
        raw = base.amount * r
    fee = _to_money(raw, base.currency)
    if minimum is not None and fee < minimum:
        fee = minimum
    if maximum is not None and fee > maximum:
        fee = maximum
    return fee


def tiered_fee(
    base: Money,
    tiers: List[Tuple[Optional["str | int | Decimal"], "str | int | Decimal"]],
) -> Money:
    """MARGINAL progressive tiered fee.

    ``tiers`` is an ascending list of ``(upper_bound, rate)``. Each band's rate
    applies only to the portion of ``base`` between the previous upper bound and
    this one. The final tier MUST have ``upper_bound=None`` (open-ended). Bounds
    are amounts in ``base``'s currency; rates are fractional decimals.
    """
    if not isinstance(base, Money):
        raise FeeError("base must be Money")
    if base.is_negative:
        raise FeeError("base must be non-negative")
    if not tiers:
        raise FeeError("at least one tier is required")
    # Validate the whole tier structure upfront so a malformed schedule fails
    # closed regardless of the base amount (which could short-circuit the walk).
    _validate_tier_structure(tiers)
    with localcontext() as ctx:
        ctx.prec = _PREC
        b = base.amount
        prev = Decimal(0)
        fee = Decimal(0)
        for idx, (upper, rate) in enumerate(tiers):
            r = _dec(rate, "tier rate")
            if r < 0:
                raise FeeError("tier rate must be non-negative")
            if upper is None:
                if idx != len(tiers) - 1:
                    raise FeeError("only the final tier may be open-ended")
                upper_d = None
            else:
                upper_d = _dec(upper, "tier upper bound")
                if upper_d <= prev:
                    raise FeeError("tier upper bounds must strictly ascend")
            band_top = b if upper_d is None else min(b, upper_d)
            if band_top > prev:
                fee += (band_top - prev) * r
            if upper_d is not None:
                prev = upper_d
            if upper_d is not None and b <= upper_d:
                break
        else:
            if tiers[-1][0] is not None:
                raise FeeError("final tier must be open-ended (upper_bound=None)")
    return _to_money(fee, base.currency)


def _validate_tier_structure(
    tiers: List[Tuple[Optional["str | int | Decimal"], "str | int | Decimal"]],
) -> None:
    """Fail closed on a malformed tier list, independent of the base amount."""
    prev: Optional[Decimal] = None
    last = len(tiers) - 1
    for idx, (upper, rate) in enumerate(tiers):
        r = _dec(rate, "tier rate")
        if r < 0:
            raise FeeError("tier rate must be non-negative")
        if upper is None:
            if idx != last:
                raise FeeError("only the final tier may be open-ended")
        else:
            upper_d = _dec(upper, "tier upper bound")
            if upper_d <= 0:
                raise FeeError("tier upper bounds must be positive")
            if prev is not None and upper_d <= prev:
                raise FeeError("tier upper bounds must strictly ascend")
            prev = upper_d
    if tiers[-1][0] is not None:
        raise FeeError("final tier must be open-ended (upper_bound=None)")
