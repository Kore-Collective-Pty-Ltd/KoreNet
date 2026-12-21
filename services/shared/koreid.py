"""Canonical KoreID primitive for KoreNet (architecture doctrine 2026-07-04).

KoreID is the root identity/lineage primitive the whole doctrine depends on:
    NO_KOREID_NO_DATA, NO_FIELD_WITHOUT_KOREID_REJECT, ENFORCE_KOREID,
    TRAIN_ONLY_KOREID_VALID, NO_CHAIN_LINK_NO_VALID_STATE, NO_SILENT_FAILURES.

Format (FIELD_LEVEL_ENFORCED, HASH_REQUIRED, PARENT_LINK_REQUIRED):

    KID-<TYPE>-<DOMAIN>-<DATE>-<HASH>

  TYPE   : record type token,   e.g. TXN, SLP, DOC, ACC, AGT   (A-Z 0-9, 2-8 chars)
  DOMAIN : business domain token, e.g. PAY, SETTLE, LEDGER, VAULT (A-Z 0-9, 2-10 chars)
  DATE   : UTC calendar date,    YYYYMMDD
  HASH   : first 16 hex chars of sha256 over the canonical payload + parent link

Design constraints:
  * Pure standard library (hashlib/json/re/datetime). No secrets, nothing hardcoded.
  * Deterministic: the same (type, domain, payload, parent, date) always mints the
    same KoreID, so records can be independently re-verified (integrity / lineage).
  * Fail-closed: enforcement helpers RAISE (KoreIdError) rather than return falsy,
    honouring NO_SILENT_FAILURES.

This module unifies the many ad-hoc ``generate_kore_id`` implementations across the
codebase into one canonical, testable source of truth.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional

__all__ = [
    "GENESIS_ROOT",
    "KoreId",
    "KoreIdError",
    "mint",
    "parse",
    "is_valid",
    "validate",
    "verify",
    "require_koreid",
    "enforce_fields",
    "canonical_payload",
]

# The single chain root every lineage ultimately links back to (CHAIN_ROOT).
GENESIS_ROOT = "GENESIS-07"

_HASH_LEN = 16
_TYPE_RE = r"[A-Z0-9]{2,8}"
_DOMAIN_RE = r"[A-Z0-9]{2,10}"
_DATE_RE = r"\d{8}"
_HASH_RE = r"[0-9a-f]{%d}" % _HASH_LEN
_TOKEN_RE = re.compile(r"^[A-Z0-9]+$")

# Full KoreID grammar. Anchored; case-sensitive by design.
_KOREID_RE = re.compile(rf"^KID-({_TYPE_RE})-({_DOMAIN_RE})-({_DATE_RE})-({_HASH_RE})$")


class KoreIdError(ValueError):
    """Raised when a KoreID is missing, malformed, or fails integrity/lineage checks.

    Fail-closed by construction: callers that let this propagate satisfy
    NO_SILENT_FAILURES.
    """


@dataclass(frozen=True)
class KoreId:
    """A parsed, structurally-valid KoreID."""

    type: str
    domain: str
    date: str  # YYYYMMDD (UTC)
    hash: str  # 16 hex chars

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"KID-{self.type}-{self.domain}-{self.date}-{self.hash}"


def canonical_payload(payload: Any) -> bytes:
    """Deterministically serialise a payload for hashing.

    Mappings/lists are JSON-encoded with sorted keys and no insignificant
    whitespace so that logically-equal payloads always hash identically,
    regardless of key ordering. Non-JSON values fall back to ``repr``.
    """
    try:
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        ).encode("utf-8")
    except (TypeError, ValueError):
        return repr(payload).encode("utf-8")


def _norm_token(name: str, value: str, pattern: str) -> str:
    token = (value or "").strip().upper()
    if not token or not _TOKEN_RE.match(token):
        raise KoreIdError(f"invalid KoreID {name}: {value!r} (must match {pattern})")
    if not re.fullmatch(pattern, token):
        raise KoreIdError(f"invalid KoreID {name}: {value!r} (must match {pattern})")
    return token


def mint(
    type: str,
    domain: str,
    payload: Any,
    parent: str = GENESIS_ROOT,
    *,
    when: Optional[datetime] = None,
) -> str:
    """Mint a canonical KoreID for ``payload`` linked to ``parent``.

    Args:
        type:    record type token (e.g. ``"TXN"``).
        domain:  business domain token (e.g. ``"PAY"``).
        payload: the record contents the id commits to (any JSON-able value).
        parent:  parent KoreID for lineage (PARENT_LINK_REQUIRED). Defaults to the
                 chain root ``GENESIS-07`` for genesis records; otherwise pass the
                 parent's KoreID so the hash binds the lineage.
        when:    UTC timestamp for the DATE segment (defaults to now, UTC).

    Returns:
        A ``KID-<TYPE>-<DOMAIN>-<DATE>-<HASH>`` string.

    Raises:
        KoreIdError: if type/domain are invalid, or parent is not GENESIS-07 nor a
                     valid KoreID (NO_CHAIN_LINK_NO_VALID_STATE).
    """
    t = _norm_token("type", type, _TYPE_RE)
    d = _norm_token("domain", domain, _DOMAIN_RE)

    if parent != GENESIS_ROOT and not is_valid(parent):
        raise KoreIdError(
            f"parent link must be {GENESIS_ROOT!r} or a valid KoreID, got {parent!r}"
        )

    when = (when or datetime.now(timezone.utc)).astimezone(timezone.utc)
    date = when.strftime("%Y%m%d")

    seed = b"\x1f".join(
        [
            t.encode(),
            d.encode(),
            date.encode(),
            parent.encode("utf-8"),
            canonical_payload(payload),
        ]
    )
    digest = hashlib.sha256(seed).hexdigest()[:_HASH_LEN]
    return f"KID-{t}-{d}-{date}-{digest}"


def parse(value: str) -> KoreId:
    """Parse a KoreID string into its components, or raise KoreIdError."""
    if not isinstance(value, str):
        raise KoreIdError(f"KoreID must be a string, got {type(value).__name__}")
    m = _KOREID_RE.match(value.strip())
    if not m:
        raise KoreIdError(f"malformed KoreID: {value!r}")
    date = m.group(3)
    try:
        datetime.strptime(date, "%Y%m%d")
    except ValueError:
        raise KoreIdError(f"invalid KoreID date segment: {date!r}")
    return KoreId(type=m.group(1), domain=m.group(2), date=date, hash=m.group(4))


def is_valid(value: Any) -> bool:
    """Return True iff ``value`` is a structurally-valid KoreID (never raises)."""
    try:
        parse(value)  # type: ignore[arg-type]
        return True
    except KoreIdError:
        return False


def validate(value: str) -> KoreId:
    """Alias of :func:`parse` — validate-or-raise, returning the parsed KoreID."""
    return parse(value)


def verify(
    value: str, type: str, domain: str, payload: Any, parent: str = GENESIS_ROOT
) -> bool:
    """Verify a KoreID's HASH against its committed inputs (integrity + lineage).

    Recomputes the id from ``(type, domain, payload, parent)`` on the KoreID's own
    DATE segment and compares. Returns True only on an exact match — any tamper of
    payload, type, domain, date, or parent link fails. Never raises; a malformed id
    simply returns False.
    """
    try:
        parsed = parse(value)
    except KoreIdError:
        return False
    try:
        t = _norm_token("type", type, _TYPE_RE)
        d = _norm_token("domain", domain, _DOMAIN_RE)
    except KoreIdError:
        return False
    when = datetime.strptime(parsed.date, "%Y%m%d").replace(tzinfo=timezone.utc)
    expected = mint(t, d, payload, parent=parent, when=when)
    return expected == value


def require_koreid(
    record: Mapping[str, Any],
    field: str = "kore_id",
    *,
    context: str = "record",
) -> str:
    """Enforce that ``record[field]`` is present and a valid KoreID; else raise.

    Implements NO_KOREID_NO_DATA / NO_FIELD_WITHOUT_KOREID_REJECT fail-closed.
    Returns the validated KoreID string.
    """
    if not isinstance(record, Mapping):
        raise KoreIdError(f"{context}: expected a mapping, got {type(record).__name__}")
    value = record.get(field)
    if value is None or value == "":
        raise KoreIdError(
            f"{context}: missing required KoreID field {field!r} (NO_KOREID_NO_DATA)"
        )
    if not is_valid(value):
        raise KoreIdError(
            f"{context}: field {field!r} is not a valid KoreID: {value!r}"
        )
    return value  # type: ignore[return-value]


def enforce_fields(
    record: Mapping[str, Any],
    fields: Iterable[str],
    *,
    context: str = "record",
) -> None:
    """Field-level enforcement: every named field must hold a valid KoreID.

    Raises KoreIdError on the first offending field (FIELD_LEVEL_ENFORCED,
    NO_SILENT_FAILURES).
    """
    for f in fields:
        require_koreid(record, f, context=context)
