"""KorePricing valuation engine — real, deterministic, exact-decimal math.

Pure functions, no I/O. Every computation runs in a fixed high-precision decimal
context (prec=50) so results are deterministic across machines, and every
Money-returning function quantizes to the currency's ISO 4217 minor-unit scale
with ROUND_HALF_UP at the boundary. Malformed input FAILS CLOSED (``PricingError``).

Implemented:
  * ``present_value``   — PV of dated cash flows discounted at a per-period rate
    using EXACT integer powers (1+r)**k.
  * ``price_bond``      — clean price per 100 face of a fixed-coupon bond given a
    yield to maturity, ``periods`` coupon periods and ``freq`` periods/year.
  * ``accrued_interest``— straight-line accrued coupon for a part-period.
  * ``mark_to_market``  — quantity x unit price, as Money.
  * ``unrealized_pnl``  — market value minus cost, as Money.

Discounting uses integer exponents only, so the arithmetic is rational and
exact to the working precision — no floating point, no iterative solving.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import List, Tuple

from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "PricingError",
    "present_value",
    "price_bond",
    "accrued_interest",
    "mark_to_market",
    "unrealized_pnl",
    "PRICE_SCALE",
]

# Prices are quoted per 100 face to 6 decimal places (market convention).
PRICE_SCALE = Decimal("0.000001")
_PREC = 50


class PricingError(Exception):
    """Raised on any invalid pricing input (fail-closed)."""


def _dec(value: "str | int | Decimal", what: str) -> Decimal:
    if isinstance(value, float):
        raise PricingError(f"{what} must not be float (precision loss)")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise PricingError(f"invalid {what}: {value!r}") from exc


def _to_money(amount: Decimal, currency: str) -> Money:
    cur = currency.upper()
    if cur not in CURRENCY_MINOR_UNITS:
        raise PricingError(f"unsupported currency: {currency!r}")
    quantum = Decimal(1).scaleb(-CURRENCY_MINOR_UNITS[cur])
    return Money(amount.quantize(quantum, rounding=ROUND_HALF_UP), cur)


def present_value(
    cashflows: List[Tuple[int, "str | int | Decimal"]],
    per_period_rate: "str | int | Decimal",
    currency: str,
) -> Money:
    """PV of ``(period, amount)`` cash flows at an exact per-period rate."""
    rate = _dec(per_period_rate, "per_period_rate")
    if rate <= Decimal("-1"):
        raise PricingError("per_period_rate must be greater than -1")
    with localcontext() as ctx:
        ctx.prec = _PREC
        one_plus = Decimal(1) + rate
        total = Decimal(0)
        for period, amount in cashflows:
            if not isinstance(period, int) or period < 0:
                raise PricingError("cash-flow period must be a non-negative integer")
            cf = _dec(amount, "cash-flow amount")
            total += cf / (one_plus**period)
    return _to_money(total, currency)


def price_bond(
    face: "str | int | Decimal",
    coupon_rate: "str | int | Decimal",
    ytm: "str | int | Decimal",
    periods: int,
    freq: int = 1,
) -> Decimal:
    """Clean price per 100 face of a fixed-coupon bond at a given YTM.

    ``coupon_rate`` and ``ytm`` are annual decimals (e.g. 0.05 for 5%). Returns a
    Decimal price per 100 face, quantized to 6 dp.
    """
    face_d = _dec(face, "face")
    cpn = _dec(coupon_rate, "coupon_rate")
    y = _dec(ytm, "ytm")
    if not isinstance(periods, int) or periods <= 0:
        raise PricingError("periods must be a positive integer")
    if not isinstance(freq, int) or freq <= 0:
        raise PricingError("freq must be a positive integer")
    if face_d <= 0:
        raise PricingError("face must be positive")
    with localcontext() as ctx:
        ctx.prec = _PREC
        per_rate = y / Decimal(freq)
        if per_rate <= Decimal("-1"):
            raise PricingError("periodic yield must be greater than -1")
        coupon = face_d * cpn / Decimal(freq)
        one_plus = Decimal(1) + per_rate
        price = Decimal(0)
        for k in range(1, periods + 1):
            price += coupon / (one_plus**k)
        price += face_d / (one_plus**periods)
        # normalise to price per 100 face
        per_100 = price / face_d * Decimal(100)
    return per_100.quantize(PRICE_SCALE, rounding=ROUND_HALF_UP)


def accrued_interest(
    face: "str | int | Decimal",
    coupon_rate: "str | int | Decimal",
    accrued_days: int,
    days_in_period: int,
    freq: int,
    currency: str,
) -> Money:
    """Straight-line accrued coupon for a part-period (day-count fraction)."""
    face_d = _dec(face, "face")
    cpn = _dec(coupon_rate, "coupon_rate")
    if face_d <= 0 or cpn < 0:
        raise PricingError("face must be positive and coupon_rate non-negative")
    if not isinstance(accrued_days, int) or accrued_days < 0:
        raise PricingError("accrued_days must be a non-negative integer")
    if not isinstance(days_in_period, int) or days_in_period <= 0:
        raise PricingError("days_in_period must be a positive integer")
    if accrued_days > days_in_period:
        raise PricingError("accrued_days cannot exceed days_in_period")
    if not isinstance(freq, int) or freq <= 0:
        raise PricingError("freq must be a positive integer")
    with localcontext() as ctx:
        ctx.prec = _PREC
        coupon_per_period = face_d * cpn / Decimal(freq)
        accrued = coupon_per_period * Decimal(accrued_days) / Decimal(days_in_period)
    return _to_money(accrued, currency)


def mark_to_market(quantity: "str | int | Decimal", unit_price: Money) -> Money:
    """Quantity x unit price as Money (quantity is dimensionless units)."""
    if not isinstance(unit_price, Money):
        raise PricingError("unit_price must be Money")
    qty = _dec(quantity, "quantity")
    if qty < 0:
        raise PricingError("quantity must be non-negative")
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = qty * unit_price.amount
    return _to_money(value, unit_price.currency)


def unrealized_pnl(cost: Money, market: Money) -> Money:
    """Market value minus cost. Both must share a currency."""
    if not isinstance(cost, Money) or not isinstance(market, Money):
        raise PricingError("cost and market must be Money")
    if cost.currency != market.currency:
        raise PricingError("cost and market currencies must match")
    return market.subtract(cost)
