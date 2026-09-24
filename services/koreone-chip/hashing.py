"""KoreOne chip — canonicalization, hashing & tokenization primitives.

Privacy contract (mirrors ``korecard-issuing/pan.py``): raw PII (names, national
IDs, passport numbers, membership numbers, ICCIDs, biometric samples) is NEVER
stored on-chip or in an event. Callers convert it at the boundary into one of:

  * a **SHA-256 hash** (irreversible, non-keyed) — for identity/allergy/contact
    digests used only for equality / integrity checks;
  * an **HMAC-SHA256 token** (irreversible, keyed) — for membership / document /
    ICCID references that must be stable but unlinkable without the key.

Canonical JSON (sorted keys, compact separators, UTF-8) gives a deterministic
byte string for hashing and for the attestation signature so a signature can be
re-verified independently.

Fail-closed: an empty value or (in production) a missing tokenization key RAISES.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Mapping

__all__ = [
    "HashError",
    "canonical_json",
    "sha256_hex",
    "pii_hash",
    "tokenize",
    "tokenization_key_mode",
]

# Dev-only fallback tokenization key. In production KORECHIP_TOKENIZATION_KEY is
# injected from Key Vault via Workload Identity and KORECHIP_REQUIRE_TOKENIZATION_KEY
# is "true", which forbids this fallback (fail-closed).
_DEV_FALLBACK_KEY = "koreone-chip-dev-tokenization-key-not-for-production"


class HashError(Exception):
    """Raised on invalid hashing / tokenization input (fail-closed)."""


def canonical_json(obj: Any) -> bytes:
    """Deterministic UTF-8 JSON: sorted keys, no insignificant whitespace."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_hex(data: "str | bytes | Mapping[str, Any]") -> str:
    """Lowercase-hex SHA-256 of a string, bytes, or canonicalized mapping."""
    if isinstance(data, Mapping):
        raw = canonical_json(data)
    elif isinstance(data, str):
        raw = data.encode("utf-8")
    elif isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
    else:  # pragma: no cover - defensive
        raise HashError(f"cannot hash type {type(data).__name__}")
    if not raw:
        raise HashError("refusing to hash empty input")
    return hashlib.sha256(raw).hexdigest()


def pii_hash(*parts: Any) -> str:
    """SHA-256 over a canonical tuple of PII parts (e.g. name, dob, national id).

    The raw parts are hashed together and immediately discarded; only the digest
    is ever returned or stored.
    """
    cleaned = [str(p).strip() for p in parts if str(p).strip()]
    if not cleaned:
        raise HashError("pii_hash requires at least one non-empty part")
    return sha256_hex(canonical_json(cleaned))


def _tokenization_key() -> bytes:
    key = os.getenv("KORECHIP_TOKENIZATION_KEY", "").strip()
    if key:
        return key.encode("utf-8")
    if os.getenv("KORECHIP_REQUIRE_TOKENIZATION_KEY", "").strip().lower() == "true":
        raise HashError(
            "KORECHIP_TOKENIZATION_KEY is required (KORECHIP_REQUIRE_TOKENIZATION_KEY=true) "
            "but not set; refusing to tokenize under the dev fallback key"
        )
    return _DEV_FALLBACK_KEY.encode("utf-8")


def tokenize(value: str, *, domain: str) -> str:
    """Irreversible, deterministic HMAC-SHA256 token for a sensitive identifier.

    ``domain`` namespaces the token (e.g. ``"membership"``, ``"passport"``,
    ``"iccid"``) so the same raw value in two domains yields different tokens.
    Returns a ``<domain>_<hex>`` string; the raw value cannot be recovered.
    """
    v = (value or "").strip()
    if not v:
        raise HashError("refusing to tokenize empty value")
    d = (domain or "").strip().lower()
    if not d:
        raise HashError("tokenize requires a domain")
    mac = hmac.new(_tokenization_key(), f"{d}:{v}".encode("utf-8"), hashlib.sha256)
    return f"{d}_{mac.hexdigest()}"


def tokenization_key_mode() -> str:
    """Report whether tokenization runs under a real (KV) key or the dev fallback."""
    return "keyvault" if os.getenv("KORECHIP_TOKENIZATION_KEY", "").strip() else "software-dev"
