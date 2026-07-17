"""Deterministic money handling in integer minor units.

Platform doctrine: *never auto-correct or round money values; fail explicitly on
validation errors.* This module therefore refuses any amount that cannot be
represented exactly in the currency's minor unit, and never uses binary floats
for arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, Inexact, InvalidOperation
from typing import Union

from .errors import TreasuryClearingError

# ISO-4217 minor-unit exponents that are not the default of 2.
# Extend as corridors are onboarded; unknown currencies default to 2 dp.
_CURRENCY_EXPONENTS = {
    "JPY": 0,
    "KRW": 0,
    "CLP": 0,
    "ISK": 0,
    "VND": 0,
    "XOF": 0,
    "XAF": 0,
    "UGX": 0,
    "RWF": 0,
    "BHD": 3,
    "KWD": 3,
    "OMR": 3,
    "TND": 3,
}


class MoneyError(TreasuryClearingError):
    code = "MONEY_VALIDATION_ERROR"
    category = "settlement"


def currency_exponent(currency: str) -> int:
    return _CURRENCY_EXPONENTS.get(currency.upper(), 2)


def parse_amount(value: Union[str, int, Decimal], currency: str) -> int:
    """Parse a human amount into exact integer minor units.

    Raises :class:`MoneyError` if the value has more precision than the currency
    supports (fail closed — we do not round).
    """
    exponent = currency_exponent(currency)
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise MoneyError(f"amount '{value}' is not a valid decimal") from exc
    if dec.is_nan() or dec.is_infinite():
        raise MoneyError(f"amount '{value}' is not finite")
    quantum = Decimal(1).scaleb(-exponent)
    try:
        # Trap Inexact so any lost non-zero precision fails closed (no rounding).
        scaled = dec.quantize(quantum, context=Context(traps=[Inexact, InvalidOperation]))
    except (InvalidOperation, Inexact) as exc:
        raise MoneyError(
            f"amount '{value}' has more precision than {currency} supports "
            f"({exponent} minor-unit digits); refusing to round"
        ) from exc
    minor = int((scaled * (10 ** exponent)).to_integral_exact())
    return minor


@dataclass(frozen=True)
class Money:
    """An exact monetary amount in integer minor units, tagged with currency."""

    minor: int
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.minor, int):
            raise MoneyError("Money.minor must be an int (minor units)")
        object.__setattr__(self, "currency", self.currency.upper())

    @classmethod
    def of(cls, value: Union[str, int, Decimal], currency: str) -> "Money":
        return cls(parse_amount(value, currency), currency)

    def _check(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise MoneyError(
                f"currency mismatch: {self.currency} vs {other.currency}"
            )

    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.minor + other.minor, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.minor - other.minor, self.currency)

    @property
    def is_positive(self) -> bool:
        return self.minor > 0

    @property
    def is_zero(self) -> bool:
        return self.minor == 0

    def as_decimal(self) -> Decimal:
        exponent = currency_exponent(self.currency)
        return (Decimal(self.minor) / (10 ** exponent)).quantize(
            Decimal(1).scaleb(-exponent)
        )

    def to_dict(self) -> dict:
        return {
            "minor": self.minor,
            "currency": self.currency,
            "display": str(self.as_decimal()),
        }

    def __str__(self) -> str:
        return f"{self.as_decimal()} {self.currency}"
