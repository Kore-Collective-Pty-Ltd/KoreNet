"""KoreGL double-entry accounting engine — real, exact-decimal ledger math.

Pure functions, no I/O. Every monetary value is exact ``Money``; malformed input
FAILS CLOSED (``LedgerError``). Implements the accounting identity rules:

  * Debit-normal accounts:  ASSET, EXPENSE   (balance = debits - credits)
  * Credit-normal accounts: LIABILITY, EQUITY, REVENUE (balance = credits - debits)

Functions:
  * ``normal_side``       — the normal balance side for an account type.
  * ``validate_balanced`` — a journal must have sum(debits) == sum(credits) > 0.
  * ``account_balance``   — signed balance on an account's normal side.
  * ``trial_balance``     — aggregate debits/credits and assert they are equal.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, Iterable, List, Tuple

from money import Money

__all__ = [
    "LedgerError",
    "ACCOUNT_TYPES",
    "DEBIT_NORMAL",
    "CREDIT_NORMAL",
    "normal_side",
    "validate_balanced",
    "account_balance",
    "trial_balance",
]

DEBIT_NORMAL = frozenset({"asset", "expense"})
CREDIT_NORMAL = frozenset({"liability", "equity", "revenue"})
ACCOUNT_TYPES = DEBIT_NORMAL | CREDIT_NORMAL


class LedgerError(Exception):
    """Raised on any invalid ledger input (fail-closed)."""


def normal_side(account_type: str) -> str:
    at = account_type.lower()
    if at in DEBIT_NORMAL:
        return "debit"
    if at in CREDIT_NORMAL:
        return "credit"
    raise LedgerError(f"unknown account type: {account_type!r}")


def validate_balanced(
    lines: Iterable[Tuple[str, Money]], currency: str
) -> Tuple[Money, Money]:
    """Validate a set of ``(side, amount)`` journal lines balance.

    Requires at least two lines, every amount a positive same-currency Money, and
    ``sum(debits) == sum(credits)`` with a strictly positive total. Returns the
    ``(debit_total, credit_total)``.
    """
    debit_total = Money.zero(currency)
    credit_total = Money.zero(currency)
    count = 0
    for side, amount in lines:
        count += 1
        s = side.lower()
        if s not in ("debit", "credit"):
            raise LedgerError(f"invalid line side: {side!r}")
        if not isinstance(amount, Money):
            raise LedgerError("line amount must be Money")
        if amount.currency != currency:
            raise LedgerError("line currency must match journal currency")
        if not amount.is_positive:
            raise LedgerError("line amount must be strictly positive")
        if s == "debit":
            debit_total = debit_total.add(amount)
        else:
            credit_total = credit_total.add(amount)
    if count < 2:
        raise LedgerError("a journal entry requires at least two lines")
    if debit_total.is_zero:
        raise LedgerError("journal totals must be strictly positive")
    if debit_total != credit_total:
        raise LedgerError(
            f"journal is unbalanced: debits {debit_total} != credits {credit_total}"
        )
    return debit_total, credit_total


def account_balance(
    account_type: str, debit_total: Money, credit_total: Money
) -> Money:
    """Signed balance on the account's normal side (may be negative)."""
    if debit_total.currency != credit_total.currency:
        raise LedgerError("debit and credit totals must share a currency")
    side = normal_side(account_type)
    if side == "debit":
        return debit_total.subtract(credit_total)
    return credit_total.subtract(debit_total)


def trial_balance(
    accounts: List[Dict[str, object]], currency: str
) -> Dict[str, object]:
    """Aggregate account debit/credit totals and assert the ledger balances.

    ``accounts`` is a list of ``{"debit": Money, "credit": Money}`` dicts. Returns
    ``{"debitTotal", "creditTotal", "balanced"}`` and RAISES if the ledger does
    not balance (a fail-closed integrity guarantee).
    """
    debit_total = Money.zero(currency)
    credit_total = Money.zero(currency)
    for acct in accounts:
        d = acct["debit"]
        c = acct["credit"]
        if not isinstance(d, Money) or not isinstance(c, Money):
            raise LedgerError("account debit/credit must be Money")
        if d.currency != currency or c.currency != currency:
            raise LedgerError("account currency must match trial-balance currency")
        debit_total = debit_total.add(d)
        credit_total = credit_total.add(c)
    if debit_total != credit_total:
        raise LedgerError(
            f"trial balance does not balance: debits {debit_total} "
            f"!= credits {credit_total}"
        )
    return {
        "debitTotal": debit_total.to_dict(),
        "creditTotal": credit_total.to_dict(),
        "balanced": True,
    }
