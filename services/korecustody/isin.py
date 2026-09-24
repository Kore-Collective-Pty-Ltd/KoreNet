"""KoreCustody ISIN engine + custody quantities — real ISO 6166, no stubs.

``validate_isin`` / ``isin_check_digit`` implement the genuine ISO 6166 check
digit: each character is expanded (digits verbatim, letters A=10…Z=35), the
resulting numeric string is run through the Luhn (mod-10) algorithm doubling
every second digit from the right, and the check digit is the value that makes
the total divisible by 10. This is the same check used by every real securities
depository — verified against known ISINs (e.g. US0378331005 / Apple).

``parse_quantity`` enforces exact ``Decimal`` asset quantities (units or nominal)
— never float — with a configurable maximum scale.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

__all__ = [
    "IsinError",
    "isin_check_digit",
    "validate_isin",
    "normalize_isin",
    "parse_quantity",
]

_QUANTITY_MAX_SCALE = 6  # up to 6 dp for fractional units / nominal


class IsinError(Exception):
    """Raised on any invalid ISIN or quantity (fail-closed)."""


def _expand(body: str) -> str:
    """Expand an ISIN body to digits: digits verbatim, letters A=10…Z=35."""
    out = []
    for ch in body:
        if ch.isdigit():
            out.append(ch)
        elif ch.isalpha():
            out.append(str(ord(ch.upper()) - 55))  # 'A' (65) -> 10
        else:
            raise IsinError(f"invalid character in ISIN: {ch!r}")
    return "".join(out)


def isin_check_digit(body11: str) -> int:
    """Compute the ISO 6166 check digit for the 11-character ISIN body."""
    if len(body11) != 11:
        raise IsinError(f"ISIN body must be 11 characters, got {len(body11)}")
    digits = [int(c) for c in _expand(body11)]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        if idx % 2 == 0:  # double every second digit from the right
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - (total % 10)) % 10


def normalize_isin(isin: str) -> str:
    if isin is None:
        raise IsinError("ISIN is required")
    return isin.strip().upper().replace(" ", "")


def validate_isin(isin: str) -> str:
    """Validate an ISIN (length, structure, check digit); return it normalized."""
    s = normalize_isin(isin)
    if len(s) != 12:
        raise IsinError(f"ISIN must be 12 characters, got {len(s)}")
    if not (s[0].isalpha() and s[1].isalpha()):
        raise IsinError("ISIN must start with a 2-letter country code")
    if not s[:11].isalnum():
        raise IsinError("ISIN body must be alphanumeric")
    if not s[11].isdigit():
        raise IsinError("ISIN check digit must be numeric")
    expected = isin_check_digit(s[:11])
    if int(s[11]) != expected:
        raise IsinError(f"ISIN check digit invalid: expected {expected}, got {s[11]}")
    return s


def parse_quantity(value: "str | int | Decimal") -> Decimal:
    """Parse a strictly-positive asset quantity as exact Decimal (never float)."""
    if isinstance(value, float):
        raise IsinError("refusing to parse quantity from float (precision loss)")
    try:
        qty = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise IsinError(f"invalid quantity: {value!r}") from exc
    if qty != qty:  # NaN
        raise IsinError("quantity is NaN")
    if qty <= 0:
        raise IsinError("quantity must be strictly positive")
    if -qty.as_tuple().exponent > _QUANTITY_MAX_SCALE:
        raise IsinError(f"quantity scale exceeds {_QUANTITY_MAX_SCALE} decimal places")
    return qty
