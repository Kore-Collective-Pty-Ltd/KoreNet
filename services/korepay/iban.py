"""KorePay IBAN / BIC engine — real ISO 13616 & ISO 9362 validation.

Pure functions, no I/O. Every check FAILS CLOSED: malformed input raises
``IbanError`` rather than being silently coerced.

* ``validate_iban`` performs the full ISO 13616 check: country-specific length,
  alphanumeric structure, and the mod-97 check-digit test (ISO 7064 MOD-97-10).
* ``compute_check_digits`` derives the two check digits for a country + BBAN so
  a payment instruction can be assembled and self-verified.
* ``validate_bic`` performs the ISO 9362 structure check (8 or 11 chars).

The mod-97 test: move the leading 4 characters (country + check digits) to the
end, map each letter to a two-digit number (A=10 … Z=35), interpret the whole
string as an integer and require ``value % 97 == 1``.
"""

from __future__ import annotations

import re
from typing import Dict

__all__ = [
    "IbanError",
    "IBAN_LENGTHS",
    "normalize_iban",
    "validate_iban",
    "compute_check_digits",
    "format_iban",
    "validate_bic",
]


class IbanError(Exception):
    """Raised on any invalid IBAN / BIC (fail-closed)."""


# ISO 13616 IBAN registry — total length per ISO 3166-1 alpha-2 country code.
IBAN_LENGTHS: Dict[str, int] = {
    "AD": 24,
    "AE": 23,
    "AL": 28,
    "AT": 20,
    "AZ": 28,
    "BA": 20,
    "BE": 16,
    "BG": 22,
    "BH": 22,
    "BR": 29,
    "BY": 28,
    "CH": 21,
    "CR": 22,
    "CY": 28,
    "CZ": 24,
    "DE": 22,
    "DK": 18,
    "DO": 28,
    "EE": 20,
    "EG": 29,
    "ES": 24,
    "FI": 18,
    "FO": 18,
    "FR": 27,
    "GB": 22,
    "GE": 22,
    "GI": 23,
    "GL": 18,
    "GR": 27,
    "GT": 28,
    "HR": 21,
    "HU": 28,
    "IE": 22,
    "IL": 23,
    "IQ": 23,
    "IS": 26,
    "IT": 27,
    "JO": 30,
    "KW": 30,
    "KZ": 20,
    "LB": 28,
    "LC": 32,
    "LI": 21,
    "LT": 20,
    "LU": 20,
    "LV": 21,
    "LY": 25,
    "MC": 27,
    "MD": 24,
    "ME": 22,
    "MK": 19,
    "MR": 27,
    "MT": 31,
    "MU": 30,
    "NL": 18,
    "NO": 15,
    "PK": 24,
    "PL": 28,
    "PS": 29,
    "PT": 25,
    "QA": 29,
    "RO": 24,
    "RS": 22,
    "SA": 24,
    "SC": 31,
    "SE": 24,
    "SI": 19,
    "SK": 24,
    "SM": 27,
    "ST": 25,
    "SV": 28,
    "TL": 23,
    "TN": 24,
    "TR": 26,
    "UA": 29,
    "VA": 22,
    "VG": 24,
    "XK": 20,
}

_IBAN_CHARS = re.compile(r"^[A-Z0-9]+$")
_BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def normalize_iban(iban: str) -> str:
    """Strip spaces / separators and upper-case. Does not validate."""
    if not isinstance(iban, str):
        raise IbanError("iban must be a string")
    cleaned = iban.replace(" ", "").replace("-", "").upper()
    if not cleaned:
        raise IbanError("iban is empty")
    return cleaned


def _mod97(value: str) -> int:
    """ISO 7064 MOD-97-10 over an already-rearranged alphanumeric string."""
    total = 0
    for ch in value:
        if ch.isdigit():
            total = (total * 10 + int(ch)) % 97
        elif "A" <= ch <= "Z":
            # letter -> two-digit number (A=10 .. Z=35)
            num = ord(ch) - 55
            total = (total * 100 + num) % 97
        else:
            raise IbanError(f"illegal character in IBAN: {ch!r}")
    return total


def validate_iban(iban: str) -> str:
    """Validate an IBAN per ISO 13616. Returns the normalized IBAN or raises."""
    norm = normalize_iban(iban)
    if not _IBAN_CHARS.match(norm):
        raise IbanError("IBAN contains non-alphanumeric characters")
    if len(norm) < 5:
        raise IbanError("IBAN too short")
    country = norm[:2]
    if not country.isalpha():
        raise IbanError("IBAN must begin with a 2-letter country code")
    expected = IBAN_LENGTHS.get(country)
    if expected is None:
        raise IbanError(f"unknown IBAN country code: {country}")
    if len(norm) != expected:
        raise IbanError(f"IBAN length {len(norm)} != {expected} expected for {country}")
    if not norm[2:4].isdigit():
        raise IbanError("IBAN check digits must be numeric")
    # move first 4 chars to the end, then mod-97 must equal 1
    rearranged = norm[4:] + norm[:4]
    if _mod97(rearranged) != 1:
        raise IbanError("IBAN check digits failed mod-97 validation")
    return norm


def compute_check_digits(country: str, bban: str) -> str:
    """Compute the two ISO 13616 check digits for a country code + BBAN."""
    country = country.upper()
    bban = bban.replace(" ", "").upper()
    if len(country) != 2 or not country.isalpha():
        raise IbanError("country must be a 2-letter code")
    if not _IBAN_CHARS.match(bban):
        raise IbanError("BBAN contains non-alphanumeric characters")
    # check digits are "00" for the computation, then 98 - (mod97)
    rearranged = bban + country + "00"
    check = 98 - _mod97(rearranged)
    return f"{check:02d}"


def format_iban(iban: str) -> str:
    """Group a validated IBAN into space-separated blocks of four."""
    norm = validate_iban(iban)
    return " ".join(norm[i : i + 4] for i in range(0, len(norm), 4))


def validate_bic(bic: str) -> str:
    """Validate an ISO 9362 BIC (8 or 11 chars). Returns normalized BIC."""
    if not isinstance(bic, str):
        raise IbanError("bic must be a string")
    norm = bic.replace(" ", "").upper()
    if len(norm) not in (8, 11):
        raise IbanError("BIC must be 8 or 11 characters")
    if not _BIC_RE.match(norm):
        raise IbanError("BIC structure is invalid (ISO 9362)")
    if norm[4:6] not in IBAN_LENGTHS and not norm[4:6].isalpha():
        raise IbanError("BIC country code must be alphabetic")
    return norm
