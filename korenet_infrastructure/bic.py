"""
Hardcoded BIC (Bank Identifier Code) verification for KoreNet SWIFT paths.

ISO 9362 BIC structure: 4!a 2!a 2!c [3!c]
  Positions 1-4 : Institution code (letters only)
  Positions 5-6 : Country code (ISO 3166-1 alpha-2)
  Positions 7-8 : Location code (letters/digits)
  Positions 9-11: Branch code (optional; "XXX" = head office)

CRITICAL: BICs containing the substring "ABOR" are KNOWN PLACEHOLDERS
that were inserted during dev/test and must never reach a live SWIFT
message. If an ABOR-pattern BIC is allowed through, it causes:
  1) gpi Tracker indexing failure (sender BIC not in gpi participant DB)
  2) Silent loss of receiver-side UETR searchability
  3) MT199 NACK from the SWIFT Alliance Lite2 gateway

This module is the single enforcement point — all SWIFT message generation
paths MUST call ``verify_bic()`` before emitting Block 1 / Block 2 / the
ISO 20022 ``<InstgAgt>`` / ``<InstdAgt>`` elements.
"""

from __future__ import annotations

import re
from typing import Optional

__all__ = [
    "BICVerificationError",
    "verify_bic",
    "is_valid_bic_format",
    "is_production_bic",
]


class BICVerificationError(ValueError):
    """Raised when a BIC fails hardcoded verification."""

    def __init__(self, bic: str, reason: str):
        self.bic = bic
        self.reason = reason
        super().__init__(f"BIC verification failed for '{bic}': {reason}")


# ── ISO 9362 format regex ─────────────────────────────────────────────────
# 8-char (head office implied) or 11-char (explicit branch).
_BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")

# ── ABOR blocklist ────────────────────────────────────────────────────────
# Any BIC whose 8/11-char form contains the substring "ABOR" is rejected.
# These are known test/placeholder values that slipped into deployment
# scripts and topology configs. The pattern catches:
#   BABORUGK, CCEIABORCM, SBNAABORNX, and any future ABOR-pattern placeholder.
_ABOR_PATTERN = re.compile(r"ABOR", re.IGNORECASE)

# ── Known placeholder BICs (explicit blocklist) ───────────────────────────
# These are exact BICs found in the codebase that are confirmed fake/placeholder.
# This is a belt-and-suspenders check: BABORUGK / CCEIABORCM / SBNAABORNX are
# already caught by _ABOR_PATTERN above (substring match), but listing them
# explicitly here also flags them by exact-match so static analysis and
# downstream grep-based audits can find them deterministically. TESTXX00,
# TESTXX01, and XXXXXX0X are non-ABOR placeholders that only the explicit
# list catches.
_BLOCKLISTED_BICS = frozenset(
    {
        "BABORUGK",
        "CCEIABORCM",
        "SBNAABORNX",
        "MERCBORERZJ",  # synthetic — does NOT contain "ABOR" but is a known placeholder
        "TESTXX00",
        "TESTXX01",
        "XXXXXX0X",
    }
)

# ── ISO 3166-1 alpha-2 country codes (positions 5-6) ─────────────────────
# Complete set — a BIC with positions 5-6 not in this set is invalid.
_ISO_3166_ALPHA2 = frozenset(
    {
        "AD",
        "AE",
        "AF",
        "AG",
        "AI",
        "AL",
        "AM",
        "AO",
        "AQ",
        "AR",
        "AS",
        "AT",
        "AU",
        "AW",
        "AX",
        "AZ",
        "BA",
        "BB",
        "BD",
        "BE",
        "BF",
        "BG",
        "BH",
        "BI",
        "BJ",
        "BL",
        "BM",
        "BN",
        "BO",
        "BR",
        "BS",
        "BT",
        "BV",
        "BW",
        "BY",
        "BZ",
        "CA",
        "CC",
        "CD",
        "CF",
        "CG",
        "CH",
        "CI",
        "CK",
        "CL",
        "CM",
        "CN",
        "CO",
        "CR",
        "CU",
        "CV",
        "CW",
        "CX",
        "CY",
        "CZ",
        "DE",
        "DJ",
        "DK",
        "DM",
        "DO",
        "DZ",
        "EC",
        "EE",
        "EG",
        "EH",
        "ER",
        "ES",
        "ET",
        "FI",
        "FJ",
        "FK",
        "FM",
        "FO",
        "FR",
        "GA",
        "GB",
        "GD",
        "GE",
        "GF",
        "GG",
        "GH",
        "GI",
        "GL",
        "GM",
        "GN",
        "GP",
        "GQ",
        "GR",
        "GS",
        "GT",
        "GU",
        "GW",
        "GY",
        "HK",
        "HM",
        "HN",
        "HR",
        "HT",
        "HU",
        "ID",
        "IE",
        "IL",
        "IM",
        "IN",
        "IO",
        "IQ",
        "IR",
        "IS",
        "IT",
        "JE",
        "JM",
        "JO",
        "JP",
        "KE",
        "KG",
        "KH",
        "KI",
        "KM",
        "KN",
        "KP",
        "KR",
        "KW",
        "KY",
        "KZ",
        "LA",
        "LB",
        "LC",
        "LI",
        "LK",
        "LR",
        "LS",
        "LT",
        "LU",
        "LV",
        "LY",
        "MA",
        "MC",
        "MD",
        "ME",
        "MF",
        "MG",
        "MH",
        "MK",
        "ML",
        "MM",
        "MN",
        "MO",
        "MP",
        "MQ",
        "MR",
        "MS",
        "MT",
        "MU",
        "MV",
        "MW",
        "MX",
        "MY",
        "MZ",
        "NA",
        "NC",
        "NE",
        "NF",
        "NG",
        "NI",
        "NL",
        "NO",
        "NP",
        "NR",
        "NU",
        "NZ",
        "OM",
        "PA",
        "PE",
        "PF",
        "PG",
        "PH",
        "PK",
        "PL",
        "PM",
        "PN",
        "PR",
        "PS",
        "PT",
        "PW",
        "PY",
        "QA",
        "RE",
        "RO",
        "RS",
        "RU",
        "RW",
        "SA",
        "SB",
        "SC",
        "SD",
        "SE",
        "SG",
        "SH",
        "SI",
        "SK",
        "SL",
        "SM",
        "SN",
        "SO",
        "SR",
        "SS",
        "ST",
        "SV",
        "SX",
        "SY",
        "SZ",
        "TC",
        "TD",
        "TF",
        "TG",
        "TH",
        "TJ",
        "TK",
        "TL",
        "TM",
        "TN",
        "TO",
        "TR",
        "TT",
        "TV",
        "TW",
        "TZ",
        "UA",
        "UG",
        "UM",
        "US",
        "UY",
        "UZ",
        "VA",
        "VC",
        "VE",
        "VG",
        "VI",
        "VN",
        "VU",
        "WF",
        "WS",
        "XK",
        "YE",
        "YT",
        "ZA",
        "ZM",
        "ZW",
    }
)

# ── Test/non-production location codes (positions 7-8) ───────────────────
# SWIFT reserves location codes ending in '0' or '1' for testing:
#   Position 8 == '0' → test & training BIC (passive participant)
#   Position 8 == '1' → designated test & training BIC
_TEST_LOCATION_CHARS = frozenset({"0", "1"})


def is_valid_bic_format(bic: str) -> bool:
    """Return True if *bic* matches ISO 9362 structural rules (8 or 11 chars)."""
    if not bic:
        return False
    return bool(_BIC_RE.match(bic.upper().strip()))


def is_production_bic(bic: str) -> bool:
    """Return True if *bic* is NOT a test/training BIC.

    SWIFT test BICs have '0' or '1' in position 8 (the second char of
    the location code). Production BICs have 2-9 or A-Z in that position.
    """
    upper = bic.upper().strip()
    if len(upper) < 8:
        return False
    return upper[7] not in _TEST_LOCATION_CHARS


def verify_bic(
    bic: str,
    *,
    field_name: str = "BIC",
    allow_test: bool = False,
) -> str:
    """Verify *bic* against hardcoded rules. Return uppercased canonical form.

    Raises ``BICVerificationError`` on failure. The gate is fail-closed:
    anything that doesn't pass ALL checks is rejected.

    Parameters
    ----------
    bic
        The BIC to verify (8 or 11 characters).
    field_name
        Descriptive name for error messages (e.g. "sender_bic",
        "beneficiary_bic").
    allow_test
        If False (default), rejects test/training BICs (position 8 is '0'
        or '1'). Set True only in unit-test fixtures.
    """
    if not bic:
        raise BICVerificationError(
            bic or "",
            f"{field_name} is required — mandatory on every SWIFT message",
        )

    canonical = bic.upper().strip()

    # 1) ABOR placeholder pattern (CRITICAL — causes gpi tracker failure).
    # Run BEFORE the format check so an obviously-wrong placeholder gets
    # the explicit "replace with verified BIC" error rather than a generic
    # length error.
    if _ABOR_PATTERN.search(canonical):
        raise BICVerificationError(
            canonical,
            f"{field_name} contains 'ABOR' placeholder pattern — "
            f"replace with verified ISO 9362 BIC from the SWIFT directory. "
            f"ABOR-pattern BICs are known test/placeholder values that cause "
            f"gpi Tracker indexing failure and silent loss of UETR searchability.",
        )

    # 2) ISO 9362 structural format.
    if not _BIC_RE.match(canonical):
        raise BICVerificationError(
            canonical,
            f"{field_name} does not match ISO 9362 structure "
            f"(4!a 2!a 2!c [3!c]): got '{canonical}' ({len(canonical)} chars)",
        )

    # 3) Explicit blocklist.
    bic8 = canonical[:8]
    if canonical in _BLOCKLISTED_BICS or bic8 in _BLOCKLISTED_BICS:
        raise BICVerificationError(
            canonical,
            f"{field_name} is in the hardcoded blocklist of known "
            f"placeholder/test BICs: '{canonical}'",
        )

    # 4) Country code sanity (positions 5-6).
    country = canonical[4:6]
    if country not in _ISO_3166_ALPHA2:
        raise BICVerificationError(
            canonical,
            f"{field_name} has invalid country code '{country}' "
            f"(positions 5-6 must be ISO 3166-1 alpha-2)",
        )

    # 5) Test/training BIC filter (position 8).
    if not allow_test and not is_production_bic(canonical):
        raise BICVerificationError(
            canonical,
            f"{field_name} is a test/training BIC (location code position 8 "
            f"is '{canonical[7]}' — SWIFT reserves '0'/'1' for non-production). "
            f"Set allow_test=True only in test fixtures.",
        )

    return canonical


def verify_bic_pair(
    sender_bic: str,
    beneficiary_bic: str,
    *,
    intermediary_bic: Optional[str] = None,
    allow_test: bool = False,
) -> tuple:
    """Verify sender + beneficiary (and optionally intermediary) BICs.

    Returns a tuple of canonical uppercase BICs: (sender, beneficiary) or
    (sender, beneficiary, intermediary). Raises on first failure.
    """
    s = verify_bic(sender_bic, field_name="sender_bic", allow_test=allow_test)
    b = verify_bic(beneficiary_bic, field_name="beneficiary_bic", allow_test=allow_test)
    if intermediary_bic:
        i = verify_bic(
            intermediary_bic, field_name="intermediary_bic", allow_test=allow_test
        )
        return (s, b, i)
    return (s, b)
