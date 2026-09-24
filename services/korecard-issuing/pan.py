"""KoreCard PAN generation, Luhn validation & network tokenization.

PCI DSS posture: the clear Primary Account Number (PAN) is generated once at
issuance, returned to the caller exactly once, and is NEVER persisted or logged.
The card aggregate stores only:

  * ``token``  — an irreversible network token (HMAC-SHA256 of the PAN under a
    Key-Vault-derived tokenization key; deterministic so the same PAN maps to the
    same token, but the PAN cannot be recovered from the token);
  * ``bin``    — the 6-digit Bank Identification Number (issuer range, not secret);
  * ``last4``  — the last four digits (displayable, not sensitive per PCI).

The check digit is a real Luhn (mod-10) digit — generated PANs are scheme-valid.

Fail-closed: invalid BIN / length / PAN RAISES (``PanError``).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from typing import Tuple

__all__ = ["PanError", "luhn_check_digit", "is_luhn_valid", "generate_pan",
           "tokenize_pan", "bin_of", "last4_of"]


class PanError(Exception):
    """Raised on invalid PAN / BIN / length (fail-closed)."""


def _digits(s: str) -> str:
    d = s.strip().replace(" ", "")
    if not d.isdigit():
        raise PanError("PAN must contain digits only")
    return d


def _luhn_sum(number_digits: str) -> int:
    total = 0
    # process from rightmost, doubling every second digit
    for i, ch in enumerate(reversed(number_digits)):
        n = ord(ch) - 48
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total


def luhn_check_digit(payload_without_check: str) -> int:
    """The Luhn check digit that makes ``payload_without_check + d`` valid."""
    payload = _digits(payload_without_check)
    # the check digit occupies the units position, so the payload is shifted left
    s = _luhn_sum(payload + "0")
    return (10 - (s % 10)) % 10


def is_luhn_valid(pan: str) -> bool:
    d = _digits(pan)
    return _luhn_sum(d) % 10 == 0


def generate_pan(bin_prefix: str, length: int = 16) -> str:
    """Generate a scheme-valid PAN with the given BIN prefix and length.

    Uses a cryptographically secure RNG for the account section and a real Luhn
    check digit. ``length`` must be 13-19 (ISO/IEC 7812) and > len(bin)+1.
    """
    b = _digits(bin_prefix)
    if not (6 <= len(b) <= 8):
        raise PanError(f"BIN must be 6-8 digits, got {len(b)}")
    if not (13 <= length <= 19):
        raise PanError(f"PAN length must be 13-19, got {length}")
    account_len = length - len(b) - 1  # minus the check digit
    if account_len < 1:
        raise PanError("PAN length too short for the given BIN")
    account = "".join(str(secrets.randbelow(10)) for _ in range(account_len))
    payload = b + account
    return payload + str(luhn_check_digit(payload))


def _tokenization_key() -> bytes:
    key = os.getenv("KORECARD_TOKENIZATION_KEY", "").strip()
    if key:
        return key.encode("utf-8")
    # No key injected. In production this MUST fail closed — issuing real PANs
    # under a well-known dev key would be a PCI/security defect. Production is
    # signalled by KORECARD_REQUIRE_TOKENIZATION_KEY=true or a *_ENV=production.
    if _production_mode():
        raise PanError(
            "KORECARD_TOKENIZATION_KEY is not set — refusing to tokenize a PAN with the "
            "dev fallback key in production (inject the key from Key Vault). Fail-closed.")
    # Deterministic dev fallback (NOT for production PANs). Production injects the
    # key from Key Vault via KORECARD_TOKENIZATION_KEY. The fallback still yields a
    # stable, irreversible token so the service is testable offline.
    return b"korecard-dev-tokenization-key"


def _production_mode() -> bool:
    if os.getenv("KORECARD_REQUIRE_TOKENIZATION_KEY", "").strip().lower() == "true":
        return True
    for var in ("KORECARD_ENV", "KORENET_ENV", "ENVIRONMENT"):
        if os.getenv(var, "").strip().lower() in ("production", "prod"):
            return True
    return False


def tokenize_pan(pan: str) -> str:
    """Irreversible network token for a PAN (HMAC-SHA256, hex, prefixed)."""
    d = _digits(pan)
    if not is_luhn_valid(d):
        raise PanError("cannot tokenize an invalid PAN (Luhn check failed)")
    digest = hmac.new(_tokenization_key(), d.encode("utf-8"), hashlib.sha256).hexdigest()
    return "tok_" + digest[:32]


def bin_of(pan: str, length: int = 6) -> str:
    d = _digits(pan)
    if len(d) < length:
        raise PanError("PAN shorter than BIN length")
    return d[:length]


def last4_of(pan: str) -> str:
    d = _digits(pan)
    if len(d) < 4:
        raise PanError("PAN shorter than 4 digits")
    return d[-4:]
