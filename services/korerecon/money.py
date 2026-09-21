"""KoreRecon money value object — exact decimal arithmetic (never float).

Canonical KoreNet ``Money`` value object (shared shape with the other
sovereign-stack verticals). All monetary values are ``decimal.Decimal`` with an
explicit currency and ISO 4217 minor-unit scale. No IEEE-754 float ever touches
money; any operation that would silently lose precision RAISES (``MoneyError``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, Inexact, InvalidOperation, MAX_EMAX, MIN_EMIN, Rounded, localcontext
from typing import Any, Dict

__all__ = ["MoneyError", "Money", "CURRENCY_MINOR_UNITS"]

CURRENCY_MINOR_UNITS: Dict[str, int] = {
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "ZAR": 2,
    "AED": 2,
    "CHF": 2,
    "AUD": 2,
    "CAD": 2,
    "SGD": 2,
    "HKD": 2,
    "CNY": 2,
    "NGN": 2,
    "KES": 2,
    "INR": 2,
    "NZD": 2,
    "SEK": 2,
    "NOK": 2,
    "DKK": 2,
    "PLN": 2,
    "MXN": 2,
    "BRL": 2,
    "JPY": 0,
    "KRW": 0,
    "BHD": 3,
    "KWD": 3,
    "OMR": 3,
    "TND": 3,
}


class MoneyError(Exception):
    """Raised on any invalid money construction or operation (fail-closed)."""


@dataclass(frozen=True)
class Money:
    """An immutable (amount, currency) pair with exact decimal semantics."""

    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        cur = self.currency.upper()
        if cur not in CURRENCY_MINOR_UNITS:
            raise MoneyError(f"unsupported currency: {self.currency!r}")
        object.__setattr__(self, "currency", cur)
        if not isinstance(self.amount, Decimal):
            raise MoneyError("amount must be Decimal (never float)")
        if not self.amount.is_finite():
            raise MoneyError("amount must be finite")
        exponent = -self.amount.as_tuple().exponent
        if exponent > self.minor_units:
            raise MoneyError(
                f"amount {self.amount} exceeds {cur} minor-unit scale "
                f"({self.minor_units}) — would require rounding"
            )

    @classmethod
    def of(cls, amount: "str | int | Decimal", currency: str) -> "Money":
        if isinstance(amount, float):
            raise MoneyError("refusing to build Money from float (precision loss)")
        try:
            dec = Decimal(str(amount))
        except (InvalidOperation, ValueError) as exc:
            raise MoneyError(f"invalid amount: {amount!r}") from exc
        return cls(dec, currency)

    @classmethod
    def zero(cls, currency: str) -> "Money":
        cur = currency.upper()
        if cur not in CURRENCY_MINOR_UNITS:
            raise MoneyError(f"unsupported currency: {currency!r}")
        return cls(Decimal(0), cur)

    @property
    def minor_units(self) -> int:
        return CURRENCY_MINOR_UNITS[self.currency]

    @property
    def is_zero(self) -> bool:
        return self.amount == 0

    @property
    def is_negative(self) -> bool:
        return self.amount < 0

    @property
    def is_positive(self) -> bool:
        return self.amount > 0

    def _check(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise MoneyError("operand is not Money")
        if other.currency != self.currency:
            raise MoneyError(f"currency mismatch: {self.currency} vs {other.currency}")

    def add(self, other: "Money") -> "Money":
        self._check(other)
        with localcontext(self._arithmetic_context(other)):
            return Money(self.amount + other.amount, self.currency)

    def subtract(self, other: "Money") -> "Money":
        self._check(other)
        with localcontext(self._arithmetic_context(other)):
            return Money(self.amount - other.amount, self.currency)

    def _arithmetic_context(self, other: "Money") -> Context:
        exponent = min(self.amount.as_tuple().exponent, other.amount.as_tuple().exponent)
        precision = max(
            len(value.as_tuple().digits) + value.as_tuple().exponent - exponent
            for value in (self.amount, other.amount)
        ) + 1
        return Context(prec=precision, Emin=MIN_EMIN, Emax=MAX_EMAX,
                       traps=[Inexact, Rounded, InvalidOperation])

    def abs(self) -> "Money":
        return Money(self.amount.copy_abs(), self.currency)

    def __add__(self, other: "Money") -> "Money":
        return self.add(other)

    def __sub__(self, other: "Money") -> "Money":
        return self.subtract(other)

    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount < other.amount

    def __le__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount <= other.amount

    def __gt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount > other.amount

    def __ge__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount >= other.amount

    def to_string(self) -> str:
        return format(self.amount, f".{self.minor_units}f")

    def to_dict(self) -> Dict[str, Any]:
        return {"amount": self.to_string(), "currency": self.currency}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Money":
        return cls.of(d["amount"], d["currency"])

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.to_string()} {self.currency}"
