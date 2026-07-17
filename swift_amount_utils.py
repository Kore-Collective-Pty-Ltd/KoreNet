"""Shared SWIFT MT formatting helpers.

Single source of truth for SWIFT field formatting so payment-artifact
generators cannot drift on value date or amount representation.

SWIFT MT amount convention (field 32A / 33B): the decimal separator is a
COMMA, there is NO thousands separator, and the fractional part is always
present. Using a period decimal (e.g. ``10000000.00``) or thousands
separators (e.g. ``10,000,000.00``) is non-conformant and can be rejected by
the receiving institution.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal


def swift_amount(value, decimals: int = 2) -> str:
    """Format a monetary value as a SWIFT amount string.

    No thousands separator, comma decimal separator, fixed fractional digits.
    Exact decimal arithmetic only -- never IEEE-754 float rounding.

    >>> swift_amount(Decimal("2720007000.00"))
    '2720007000,00'
    >>> swift_amount(10000000)
    '10000000,00'
    """
    quant = Decimal(1).scaleb(-decimals)
    amount = Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP)
    return f"{amount:.{decimals}f}".replace(".", ",")


def swift_value_date(ts=None) -> str:
    """Return a SWIFT field 32A value date (YYMMDD).

    Bind to a caller-supplied canonical timestamp (str ISO-8601 or datetime)
    so the value date cannot drift from message-build time. Falls back to the
    current UTC date only when no timestamp is supplied.
    """
    if ts is None:
        dt = datetime.now(timezone.utc)
    elif isinstance(ts, str):
        dt = datetime.fromisoformat(ts)
    else:
        dt = ts
    return dt.strftime("%y%m%d")


def swift_field_32a(currency: str, value, ts=None, decimals: int = 2) -> str:
    """Build the value of SWIFT field 32A: ``<YYMMDD><CCY><amount>``."""
    return f"{swift_value_date(ts)}{currency}{swift_amount(value, decimals)}"
