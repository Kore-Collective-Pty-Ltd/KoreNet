"""
Canonical UETR (Unique End-to-end Transaction Reference) handling.

The SWIFT gpi / ISO 20022 standard for UETR is a UUID v4 in canonical
hyphenated lowercase form (8-4-4-4-12, 36 characters total). This module
is the single source of truth for the canonical form across KoreNet
Python services: payments, banking-portal, crm-portal, swift-dashboard
and the SWIFT connector all delegate validation/normalization here.

UETRs are mandatory on every transfer and payment. They must be:
  * generated as UUID v4 (random)
  * formatted lowercase, with hyphens, 36 chars
  * permanently visible on the payment record
  * indexed for receiver-side search (both sender and receiver banks)

Callers that accept user/operator input should use ``canonical_uetr`` to
both validate and normalize before persisting or dispatching to a rail.
"""

from __future__ import annotations

import re
import uuid
from typing import Optional

__all__ = [
    "UETR_CANONICAL_RE",
    "UETR_HEX32_RE",
    "canonical_uetr",
    "coerce_uetr",
    "is_canonical_uetr",
    "is_uuid_v4",
    "lookup_uetr",
    "new_uetr",
    "uetr_lookup_forms",
]


# Canonical SWIFT gpi UETR: lowercase UUID v4 with hyphens.
# Version nibble (13th char) MUST be '4'; variant nibble (17th char) MUST be 8/9/a/b.
UETR_CANONICAL_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)

# Permissive: 32-char hex (no hyphens). Accepted as input only; output is canonical.
UETR_HEX32_RE = re.compile(r"^[0-9a-fA-F]{32}$")


def new_uetr() -> str:
    """Return a fresh, canonical UUID v4 UETR (lowercase, hyphenated, 36 chars)."""
    return str(uuid.uuid4())


def is_uuid_v4(value: str) -> bool:
    """Return True if *value* parses as a UUID v4."""
    if not value:
        return False
    try:
        parsed = uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return False
    return parsed.version == 4


def is_canonical_uetr(value: str) -> bool:
    """Return True if *value* is a canonical SWIFT gpi UETR.

    Canonical means: lowercase, hyphenated, UUID v4, 36 characters total.
    """
    return bool(value and UETR_CANONICAL_RE.match(value))


def canonical_uetr(value: str) -> str:
    """Normalize *value* to a canonical UETR or raise ``ValueError``.

    Accepts canonical UUIDs (any case), 32-char hex strings, ``urn:uuid:`` /
    braced UUIDs. Rejects non-v4 UUIDs (e.g. v1, v3, v5) so we never emit
    something the SWIFT gpi Tracker would refuse.
    """
    if not value:
        raise ValueError(
            "UETR is required (mandatory on every transfer/payment); got empty value"
        )
    raw = str(value).strip().lower()
    # Fast path: already canonical.
    if UETR_CANONICAL_RE.match(raw):
        return raw
    # 32-char hex (no hyphens). Re-insert hyphens, then validate as v4.
    if UETR_HEX32_RE.match(raw):
        raw = f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"
    # Permissive parse for ``urn:uuid:``, ``{...}``, or odd whitespace.
    try:
        parsed = uuid.UUID(raw)
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError(
            f"UETR is not a valid UUID v4: '{value}'. "
            f"Must be lowercase hyphenated UUID v4 (36 chars)."
        ) from exc
    if parsed.version != 4:
        raise ValueError(f"UETR must be UUID v4 (got v{parsed.version}): '{value}'.")
    canonical = str(parsed)
    if not UETR_CANONICAL_RE.match(canonical):
        # Defensive: should not happen given the regex covers all v4 UUIDs.
        raise ValueError(
            f"UETR failed canonical-form check after normalization: '{value}'"
        )
    return canonical


def lookup_uetr(value: str) -> str:
    """Normalize *value* for read-path lookups (search / track / reconcile).

    Read paths must find whatever the ledger actually stores: any UUID
    version (v1/v4/v5/…), 32-char hex, ``urn:uuid:`` envelope, braces, or
    mixed case — all normalize to the canonical dashed lowercase form.
    Only non-UUID input is rejected.

    Dispatch/emission paths (writing a UETR onto a SWIFT gpi rail) MUST keep
    using ``canonical_uetr``, which remains UUID-v4 fail-closed.
    """
    if not value:
        raise ValueError(
            "UETR is required for lookup; got empty value"
        )
    raw = str(value).strip().lower()
    if UETR_CANONICAL_RE.match(raw):
        return raw
    if UETR_HEX32_RE.match(raw):
        raw = f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"
    try:
        parsed = uuid.UUID(raw)
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError(
            f"UETR is not a valid UUID: '{value}'. "
            f"Must be a hyphenated UUID or 32-hex value (36/32 chars)."
        ) from exc
    return str(parsed)


def uetr_lookup_forms(value: str) -> list[str]:
    """All stored spellings a supplied UETR may take, for SQL matching.

    Returns canonical dashed, dashless-hex, urn:uuid: wrapped, and case
    variants so a single IN() covers every persisted representation.
    """
    canonical = lookup_uetr(value)
    hex32 = canonical.replace("-", "")
    return sorted({
        canonical,
        hex32,
        f"urn:uuid:{canonical}",
        f"urn:uuid:{hex32}",
        canonical.upper(),
        hex32.upper(),
    })


def coerce_uetr(value: Optional[str], *, allow_empty: bool = False) -> str:
    """Best-effort coercion that never raises.

    Returns the canonical form if possible, an empty string if ``allow_empty``
    is true and *value* is empty/unparseable, or a freshly generated UETR
    otherwise. Use this only at the edges of the system where input may be
    untrusted display data (e.g. PDF rendering) and a hard fail would block
    the user from seeing anything at all. Production code paths that emit
    a UETR onto a rail MUST use ``canonical_uetr`` (fail-closed) instead.
    """
    if not value:
        return "" if allow_empty else new_uetr()
    try:
        return canonical_uetr(value)
    except ValueError:
        return "" if allow_empty else new_uetr()
