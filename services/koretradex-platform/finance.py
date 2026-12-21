"""KoreTradeX trade-finance mathematics — exact, conservative, fail-closed.

All monetary results are exact ``Money`` (Decimal). Where a raw computation
produces sub-minor-unit precision it is quantized deterministically and
*conservatively*:

  * advanced principal / net disbursement round **DOWN** (never over-advance);
  * discount fees / charges round **UP** (never under-charge).

This asymmetry is a fail-closed safety property: rounding always favours the
financier's solvency, never the counterparty's, so accumulated rounding can
never create value out of nothing. No float is used anywhere.

Day-count follows ACT/360 or ACT/365 (``day_count`` selects the denominator).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from typing import Any, Dict

from money import Money, MoneyError

__all__ = ["FinanceError", "FinanceQuote", "compute_advance", "credit_ceiling",
           "within_credit_tolerance", "BPS_DIVISOR"]

BPS_DIVISOR = Decimal(10000)  # basis points -> fraction


class FinanceError(Exception):
    """Raised on any invalid finance computation (fail-closed)."""


def _quantum(minor_units: int) -> Decimal:
    return Decimal(1).scaleb(-minor_units)


def _quantize_money(raw: Decimal, currency: str, rounding: str) -> Money:
    cur = currency.upper()
    from money import CURRENCY_MINOR_UNITS

    if cur not in CURRENCY_MINOR_UNITS:
        raise FinanceError(f"unsupported currency: {currency!r}")
    q = raw.quantize(_quantum(CURRENCY_MINOR_UNITS[cur]), rounding=rounding)
    return Money(q, cur)


@dataclass(frozen=True)
class FinanceQuote:
    """An exact receivables/supply-chain finance quote (all amounts are Money)."""

    face: Money
    advance: Money
    fee: Money
    net_disbursement: Money
    advance_rate_bps: int
    discount_rate_bps: int
    days: int
    day_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "face": self.face.to_dict(),
            "advance": self.advance.to_dict(),
            "fee": self.fee.to_dict(),
            "netDisbursement": self.net_disbursement.to_dict(),
            "advanceRateBps": self.advance_rate_bps,
            "discountRateBps": self.discount_rate_bps,
            "days": self.days,
            "dayCount": self.day_count,
        }


def compute_advance(*, face: Money, advance_rate_bps: int, discount_rate_bps: int,
                    days: int, day_count: int = 360) -> FinanceQuote:
    """Compute a conservative finance quote for a receivable of value ``face``.

    advance          = face * advance_rate_bps / 10000                (ROUND_DOWN)
    fee              = advance * discount_rate_bps/10000 * days/dc     (ROUND_UP)
    net_disbursement = advance - fee                                  (must be >= 0)
    """
    if not isinstance(face, Money):
        raise FinanceError("face must be Money")
    if face.is_negative or face.is_zero:
        raise FinanceError("face amount must be positive")
    if not (0 < advance_rate_bps <= 10000):
        raise FinanceError(f"advance_rate_bps out of range (0,10000]: {advance_rate_bps}")
    if discount_rate_bps < 0:
        raise FinanceError(f"discount_rate_bps must be >= 0: {discount_rate_bps}")
    if days < 0:
        raise FinanceError(f"days must be >= 0: {days}")
    if day_count not in (360, 365):
        raise FinanceError(f"day_count must be 360 or 365: {day_count}")

    advance_raw = face.amount * Decimal(advance_rate_bps) / BPS_DIVISOR
    advance = _quantize_money(advance_raw, face.currency, ROUND_DOWN)

    fee_raw = (advance.amount * Decimal(discount_rate_bps) / BPS_DIVISOR
               * Decimal(days) / Decimal(day_count))
    fee = _quantize_money(fee_raw, face.currency, ROUND_UP)

    try:
        net = advance.subtract(fee)
    except MoneyError as exc:  # pragma: no cover - defensive
        raise FinanceError(str(exc)) from exc
    if net.is_negative:
        raise FinanceError("fee exceeds advance — quote would disburse a negative amount")

    return FinanceQuote(face=face, advance=advance, fee=fee, net_disbursement=net,
                        advance_rate_bps=advance_rate_bps, discount_rate_bps=discount_rate_bps,
                        days=days, day_count=day_count)


def credit_ceiling(credit: Money, tolerance_pct: int) -> Money:
    """The maximum drawable amount under a documentary credit given a +tolerance.

    UCP 600 art 30(b): a tolerance not exceeding the stated percentage is allowed
    on the credit amount. Rounds the ceiling DOWN to the currency's minor units so
    the ceiling can never be inflated by rounding.
    """
    if not isinstance(credit, Money):
        raise FinanceError("credit must be Money")
    if not (0 <= tolerance_pct <= 100):
        raise FinanceError(f"tolerance_pct out of range [0,100]: {tolerance_pct}")
    raw = credit.amount * (Decimal(100) + Decimal(tolerance_pct)) / Decimal(100)
    return _quantize_money(raw, credit.currency, ROUND_DOWN)


def within_credit_tolerance(credit: Money, drawn: Money, tolerance_pct: int) -> bool:
    """True iff ``drawn`` does not exceed the credit amount plus tolerance."""
    if credit.currency != drawn.currency:
        raise FinanceError(f"currency mismatch: {credit.currency} vs {drawn.currency}")
    return drawn.amount <= credit_ceiling(credit, tolerance_pct).amount


def day_span(start: date, end: date) -> int:
    """Whole days between two dates (>= 0). Raises if end precedes start."""
    delta = (end - start).days
    if delta < 0:
        raise FinanceError(f"end date {end} precedes start date {start}")
    return delta
