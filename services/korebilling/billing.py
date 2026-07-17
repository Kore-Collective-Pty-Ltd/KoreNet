"""KoreBilling calculation engine — real, deterministic, exact-decimal math.

Pure functions, no I/O. Money-returning functions quantize to the currency's ISO
4217 minor-unit scale with ROUND_HALF_UP at the boundary. Malformed input FAILS
CLOSED (``BillingError``). No float ever touches a monetary value.

Implemented:
  * ``line_total``    — unit price x quantity.
  * ``apply_discount``— reduce an amount by a fractional rate (0..1).
  * ``tax_amount``    — tax on a taxable base at a fractional rate.
  * ``prorate``       — straight-line proration of an amount over a day window.
  * ``sum_money``     — exact sum of same-currency Money values.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Iterable

from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "BillingError",
    "line_total",
    "apply_discount",
    "tax_amount",
    "prorate",
    "sum_money",
]

_PREC = 40


class BillingError(Exception):
    """Raised on any invalid billing input (fail-closed)."""


def _dec(value: "str | int | Decimal", what: str) -> Decimal:
    if isinstance(value, float):
        raise BillingError(f"{what} must not be float (precision loss)")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise BillingError(f"invalid {what}: {value!r}") from exc


def _to_money(amount: Decimal, currency: str) -> Money:
    cur = currency.upper()
    if cur not in CURRENCY_MINOR_UNITS:
        raise BillingError(f"unsupported currency: {currency!r}")
    quantum = Decimal(1).scaleb(-CURRENCY_MINOR_UNITS[cur])
    return Money(amount.quantize(quantum, rounding=ROUND_HALF_UP), cur)


def line_total(unit_price: Money, quantity: "str | int | Decimal") -> Money:
    """Unit price x quantity as Money (quantity may be fractional, non-negative)."""
    if not isinstance(unit_price, Money):
        raise BillingError("unit_price must be Money")
    qty = _dec(quantity, "quantity")
    if qty < 0:
        raise BillingError("quantity must be non-negative")
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = unit_price.amount * qty
    return _to_money(value, unit_price.currency)


def apply_discount(amount: Money, discount_rate: "str | int | Decimal") -> Money:
    """Reduce ``amount`` by a fractional discount rate in [0, 1]."""
    if not isinstance(amount, Money):
        raise BillingError("amount must be Money")
    rate = _dec(discount_rate, "discount_rate")
    if rate < 0 or rate > 1:
        raise BillingError("discount_rate must be between 0 and 1")
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = amount.amount * (Decimal(1) - rate)
    return _to_money(value, amount.currency)


def tax_amount(taxable: Money, tax_rate: "str | int | Decimal") -> Money:
    """Tax due on a taxable base at a non-negative fractional rate."""
    if not isinstance(taxable, Money):
        raise BillingError("taxable must be Money")
    if taxable.is_negative:
        raise BillingError("taxable base must be non-negative")
    rate = _dec(tax_rate, "tax_rate")
    if rate < 0:
        raise BillingError("tax_rate must be non-negative")
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = taxable.amount * rate
    return _to_money(value, taxable.currency)


def prorate(full_amount: Money, days_used: int, days_in_period: int) -> Money:
    """Straight-line proration of ``full_amount`` over a day window."""
    if not isinstance(full_amount, Money):
        raise BillingError("full_amount must be Money")
    if full_amount.is_negative:
        raise BillingError("full_amount must be non-negative")
    if not isinstance(days_used, int) or days_used < 0:
        raise BillingError("days_used must be a non-negative integer")
    if not isinstance(days_in_period, int) or days_in_period <= 0:
        raise BillingError("days_in_period must be a positive integer")
    if days_used > days_in_period:
        raise BillingError("days_used cannot exceed days_in_period")
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = full_amount.amount * Decimal(days_used) / Decimal(days_in_period)
    return _to_money(value, full_amount.currency)


def sum_money(values: Iterable[Money], currency: str) -> Money:
    """Exact sum of same-currency Money values (empty -> zero)."""
    total = Money.zero(currency)
    for v in values:
        if not isinstance(v, Money):
            raise BillingError("all values must be Money")
        total = total.add(v)  # add() enforces currency match
    return total
