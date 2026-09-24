"""KoreLend interest & amortization mathematics — exact, fail-closed.

All results are exact ``Money`` (Decimal). No float anywhere.

  * ``accrue_simple`` — simple interest accrual for deposits over a day-count
    period. Rounds DOWN to minor units (conservative on the bank's interest
    liability — never over-credits).
  * ``amortization_schedule`` — a standard fixed-rate annuity loan schedule:
    equal periodic payments, per-period interest = balance * periodic rate
    (ROUND_HALF_UP), principal = payment - interest, with the final installment
    adjusted so the closing balance is EXACTLY zero (no residual cent). Handles
    the zero-interest case. Fails closed if the payment can never amortize the
    balance (rate too high for the term).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, getcontext
from typing import Any, Dict, List

from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "InterestError",
    "Installment",
    "AmortizationSchedule",
    "accrue_simple",
    "amortization_schedule",
    "periodic_rate",
]

getcontext().prec = 40  # ample precision for intermediate annuity math


class InterestError(Exception):
    """Raised on any invalid interest / amortization computation (fail-closed)."""


def _quantum(minor: int) -> Decimal:
    return Decimal(1).scaleb(-minor)


def _q_money(raw: Decimal, currency: str, rounding: str) -> Money:
    cur = currency.upper()
    if cur not in CURRENCY_MINOR_UNITS:
        raise InterestError(f"unsupported currency: {currency!r}")
    return Money(
        raw.quantize(_quantum(CURRENCY_MINOR_UNITS[cur]), rounding=rounding), cur
    )


def periodic_rate(annual_rate_bps: int, periods_per_year: int) -> Decimal:
    if annual_rate_bps < 0:
        raise InterestError("annual_rate_bps must be >= 0")
    if periods_per_year <= 0:
        raise InterestError("periods_per_year must be > 0")
    return Decimal(annual_rate_bps) / Decimal(10000) / Decimal(periods_per_year)


def accrue_simple(
    *, principal: Money, annual_rate_bps: int, days: int, day_count: int = 365
) -> Money:
    """Simple interest accrued on ``principal`` over ``days`` (ROUND_DOWN)."""
    if not isinstance(principal, Money) or not principal.is_positive:
        raise InterestError("principal must be a positive Money")
    if annual_rate_bps < 0:
        raise InterestError("annual_rate_bps must be >= 0")
    if days < 0:
        raise InterestError("days must be >= 0")
    if day_count not in (360, 365):
        raise InterestError("day_count must be 360 or 365")
    raw = (
        principal.amount
        * Decimal(annual_rate_bps)
        / Decimal(10000)
        * Decimal(days)
        / Decimal(day_count)
    )
    return _q_money(raw, principal.currency, ROUND_DOWN)


@dataclass(frozen=True)
class Installment:
    period: int
    payment: Money
    principal: Money
    interest: Money
    balance: Money

    def to_dict(self) -> Dict[str, Any]:
        return {
            "period": self.period,
            "payment": self.payment.to_dict(),
            "principal": self.principal.to_dict(),
            "interest": self.interest.to_dict(),
            "closingBalance": self.balance.to_dict(),
        }


@dataclass(frozen=True)
class AmortizationSchedule:
    principal: Money
    annual_rate_bps: int
    term_months: int
    level_payment: Money
    total_interest: Money
    total_repayable: Money
    installments: List[Installment]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "principal": self.principal.to_dict(),
            "annualRateBps": self.annual_rate_bps,
            "termMonths": self.term_months,
            "levelPayment": self.level_payment.to_dict(),
            "totalInterest": self.total_interest.to_dict(),
            "totalRepayable": self.total_repayable.to_dict(),
            "installments": [i.to_dict() for i in self.installments],
        }


def amortization_schedule(
    *, principal: Money, annual_rate_bps: int, term_months: int
) -> AmortizationSchedule:
    """Build a fixed-rate monthly annuity schedule for a loan (exact, zero residual)."""
    if not isinstance(principal, Money) or not principal.is_positive:
        raise InterestError("principal must be a positive Money")
    if annual_rate_bps < 0:
        raise InterestError("annual_rate_bps must be >= 0")
    if not (1 <= term_months <= 600):
        raise InterestError("term_months must be in [1,600]")

    cur = principal.currency
    minor = principal.minor_units
    r = periodic_rate(annual_rate_bps, 12)

    if r == 0:
        level_raw = principal.amount / Decimal(term_months)
    else:
        # factor = (1+r)^n via exact repeated multiplication (integer exponent)
        factor = Decimal(1)
        one_plus_r = Decimal(1) + r
        for _ in range(term_months):
            factor *= one_plus_r
        level_raw = principal.amount * r * factor / (factor - Decimal(1))

    level = _q_money(level_raw, cur, ROUND_HALF_UP)

    # sanity: the level payment must at least cover the first period's interest,
    # otherwise the balance never amortizes (fail-closed).
    first_interest = _q_money(principal.amount * r, cur, ROUND_HALF_UP)
    if term_months > 1 and level.amount <= first_interest.amount and r > 0:
        raise InterestError(
            "level payment does not amortize the loan (rate too high for term)"
        )

    installments: List[Installment] = []
    balance = principal.amount
    total_interest = Decimal(0)
    q = _quantum(minor)
    for period in range(1, term_months + 1):
        interest_dec = (balance * r).quantize(q, rounding=ROUND_HALF_UP)
        if period == term_months:
            # final installment clears the balance exactly
            principal_dec = balance
            payment_dec = principal_dec + interest_dec
        else:
            payment_dec = level.amount
            principal_dec = payment_dec - interest_dec
            if principal_dec < 0:
                raise InterestError(
                    "negative principal component (rate too high for term)"
                )
        balance = balance - principal_dec
        total_interest += interest_dec
        installments.append(
            Installment(
                period=period,
                payment=Money(payment_dec, cur),
                principal=Money(principal_dec, cur),
                interest=Money(interest_dec, cur),
                balance=Money(balance, cur),
            )
        )

    if balance != 0:  # pragma: no cover - guaranteed by final-period clearing
        raise InterestError(f"amortization did not clear balance: residual {balance}")

    total_repayable = principal.amount + total_interest
    return AmortizationSchedule(
        principal=principal,
        annual_rate_bps=annual_rate_bps,
        term_months=term_months,
        level_payment=level,
        total_interest=Money(total_interest, cur),
        total_repayable=Money(total_repayable, cur),
        installments=installments,
    )
