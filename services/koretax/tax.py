"""KoreTax calculation engine — real, deterministic, exact-decimal tax math.

Pure functions, no I/O. Money-returning functions quantize to the currency's ISO
4217 minor-unit scale with ROUND_HALF_UP at the boundary. Malformed input FAILS
CLOSED (``TaxError``). No float ever touches a monetary value.

Implemented:
  * ``tax_on_net``      — tax on a tax-exclusive base: ``net x rate``.
  * ``tax_from_gross``  — extract tax from a tax-INCLUSIVE gross so that
    ``net + tax == gross`` exactly (tax = gross - round(gross / (1+rate))).
  * ``withholding``     — split a gross into withheld tax + net payable.
  * ``compound_tax``    — sequential compounding taxes, each levied on the
    running total including previously-added taxes.
  * ``reverse_charge``  — reverse-charge VAT (output tax == input tax; net cash
    effect zero) reported for compliance.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any, Dict, List

from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "TaxError",
    "tax_on_net",
    "tax_from_gross",
    "withholding",
    "compound_tax",
    "reverse_charge",
]

_PREC = 40


class TaxError(Exception):
    """Raised on any invalid tax input (fail-closed)."""


def _dec(value: "str | int | Decimal", what: str) -> Decimal:
    if isinstance(value, float):
        raise TaxError(f"{what} must not be float (precision loss)")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise TaxError(f"invalid {what}: {value!r}") from exc


def _to_money(amount: Decimal, currency: str) -> Money:
    cur = currency.upper()
    if cur not in CURRENCY_MINOR_UNITS:
        raise TaxError(f"unsupported currency: {currency!r}")
    quantum = Decimal(1).scaleb(-CURRENCY_MINOR_UNITS[cur])
    return Money(amount.quantize(quantum, rounding=ROUND_HALF_UP), cur)


def _rate(value: "str | int | Decimal") -> Decimal:
    r = _dec(value, "rate")
    if r < 0:
        raise TaxError("tax rate must be non-negative")
    return r


def tax_on_net(net: Money, rate: "str | int | Decimal") -> Money:
    """Tax on a tax-exclusive base: net x rate."""
    if not isinstance(net, Money):
        raise TaxError("net must be Money")
    if net.is_negative:
        raise TaxError("net must be non-negative")
    r = _rate(rate)
    with localcontext() as ctx:
        ctx.prec = _PREC
        value = net.amount * r
    return _to_money(value, net.currency)


def tax_from_gross(gross: Money, rate: "str | int | Decimal") -> Dict[str, Any]:
    """Extract tax from a tax-INCLUSIVE gross. Guarantees net + tax == gross."""
    if not isinstance(gross, Money):
        raise TaxError("gross must be Money")
    if gross.is_negative:
        raise TaxError("gross must be non-negative")
    r = _rate(rate)
    with localcontext() as ctx:
        ctx.prec = _PREC
        net_raw = gross.amount / (Decimal(1) + r)
    net = _to_money(net_raw, gross.currency)
    tax = gross.subtract(net)  # exact: net + tax == gross by construction
    return {"gross": gross.to_dict(), "net": net.to_dict(), "tax": tax.to_dict()}


def withholding(gross: Money, wht_rate: "str | int | Decimal") -> Dict[str, Any]:
    """Split a gross payment into withheld tax and net payable."""
    if not isinstance(gross, Money):
        raise TaxError("gross must be Money")
    if gross.is_negative:
        raise TaxError("gross must be non-negative")
    r = _rate(wht_rate)
    if r > 1:
        raise TaxError("withholding rate must be between 0 and 1")
    with localcontext() as ctx:
        ctx.prec = _PREC
        withheld_raw = gross.amount * r
    withheld = _to_money(withheld_raw, gross.currency)
    payable = gross.subtract(withheld)
    return {
        "gross": gross.to_dict(),
        "withheld": withheld.to_dict(),
        "payable": payable.to_dict(),
    }


def compound_tax(
    base: Money, rates: List["str | int | Decimal"]
) -> Dict[str, Any]:
    """Apply sequential compounding taxes, each on the running total.

    e.g. base 100 with rates [0.10, 0.05] -> +10 (=110) then +5.50 (=115.50).
    Returns per-tax amounts, the total tax, and the grand total.
    """
    if not isinstance(base, Money):
        raise TaxError("base must be Money")
    if base.is_negative:
        raise TaxError("base must be non-negative")
    if not rates:
        raise TaxError("at least one rate is required")
    running = base
    taxes: List[Dict[str, Any]] = []
    total_tax = Money.zero(base.currency)
    for idx, rate in enumerate(rates):
        r = _rate(rate)
        with localcontext() as ctx:
            ctx.prec = _PREC
            tax_raw = running.amount * r
        tax = _to_money(tax_raw, base.currency)
        taxes.append({"index": idx, "rate": str(r), "tax": tax.to_dict()})
        running = running.add(tax)
        total_tax = total_tax.add(tax)
    return {
        "base": base.to_dict(),
        "taxes": taxes,
        "totalTax": total_tax.to_dict(),
        "total": running.to_dict(),
    }


def reverse_charge(net: Money, rate: "str | int | Decimal") -> Dict[str, Any]:
    """Reverse-charge VAT: output tax == input tax, net cash effect zero."""
    if not isinstance(net, Money):
        raise TaxError("net must be Money")
    if net.is_negative:
        raise TaxError("net must be non-negative")
    tax = tax_on_net(net, rate)
    return {
        "net": net.to_dict(),
        "outputTax": tax.to_dict(),
        "inputTax": tax.to_dict(),
        "netCashEffect": Money.zero(net.currency).to_dict(),
    }
