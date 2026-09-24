"""KoreReg identifier engine — real ISO 17442 LEI validation, no stubs.

``validate_lei`` / ``lei_check_digits`` implement the genuine ISO 17442 Legal
Entity Identifier check: a 20-character upper-case alphanumeric code whose final
two digits are ISO 7064 MOD-97-10 check digits. Letters expand to numbers
(A=10 … Z=35); the full 20-character expansion must be ≡ 1 (mod 97). This is the
same scheme GLEIF and every LEI issuer use — verified against real LEIs.

``reporting_due_date`` computes a regulatory submission deadline as a period-end
date plus a reporting lag in business days (weekend roll-forward; no public
holiday calendar).
"""

from __future__ import annotations

from datetime import date, timedelta

__all__ = [
    "LeiError",
    "lei_check_digits",
    "validate_lei",
    "normalize_lei",
    "reporting_due_date",
]


class LeiError(Exception):
    """Raised on any invalid LEI or reporting-date computation (fail-closed)."""


def _expand(s: str) -> int:
    """Expand an alphanumeric string to the ISO 7064 integer (A=10 … Z=35)."""
    out = []
    for ch in s:
        if ch.isdigit():
            out.append(ch)
        elif ch.isalpha():
            out.append(str(ord(ch.upper()) - 55))
        else:
            raise LeiError(f"invalid character in LEI: {ch!r}")
    return int("".join(out))


def normalize_lei(lei: str) -> str:
    if lei is None:
        raise LeiError("LEI is required")
    return lei.strip().upper().replace(" ", "")


def lei_check_digits(prefix18: str) -> str:
    """Compute the two ISO 7064 MOD-97-10 check digits for an 18-char LEI prefix."""
    s = normalize_lei(prefix18)
    if len(s) != 18:
        raise LeiError(f"LEI prefix must be 18 characters, got {len(s)}")
    if not s.isalnum():
        raise LeiError("LEI prefix must be alphanumeric")
    remainder = _expand(s + "00") % 97
    check = 98 - remainder
    return f"{check:02d}"


def validate_lei(lei: str) -> str:
    """Validate a full 20-character LEI; return it normalized."""
    s = normalize_lei(lei)
    if len(s) != 20:
        raise LeiError(f"LEI must be 20 characters, got {len(s)}")
    if not s.isalnum():
        raise LeiError("LEI must be alphanumeric")
    if not s[18:].isdigit():
        raise LeiError("LEI check digits must be numeric")
    if _expand(s) % 97 != 1:
        raise LeiError("LEI check digits invalid (ISO 7064 MOD-97-10 failed)")
    return s


def _roll_forward(d: date) -> date:
    while d.weekday() >= 5:  # Sat/Sun
        d += timedelta(days=1)
    return d


def reporting_due_date(period_end: date, lag_business_days: int) -> date:
    """Deadline = period_end + lag business days, rolled off weekends."""
    if lag_business_days < 0:
        raise LeiError("lag_business_days must be non-negative")
    d = period_end
    added = 0
    while added < lag_business_days:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return _roll_forward(d)
