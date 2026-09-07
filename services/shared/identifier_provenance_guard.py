"""Fail-closed identifier-provenance guard — KoreNet anti-fabrication policy.

A securities identifier is only meaningful because a numbering agency assigned it.
No KoreNet component may record an ISIN, CUSIP or CINS as *assigned*, *registered*
or *searchable* unless evidence of that assignment is supplied at runtime. Absent
it, this guard RAISES and the caller must abort, or must record the value as an
INTERNAL_REFERENCE.

WHY A CHECK DIGIT IS NOT PROVENANCE
-----------------------------------
Every identifier this repository has minted passes its own check digit — that is
arithmetic over the preceding characters and is trivially satisfiable::

    CHASUS459     valid check digit, built from JPMorgan's BIC "CHASUS"
    KNGB23T16     valid check digit, built from "KN" + country + serial
    GBTBL02304A1  valid check digit, built from "<CC>TBL<serial>"

An ISIN derived from a CUSIP (``US`` + CUSIP + check digit) inherits whatever the
CUSIP was and adds no independent registration. So validity and provenance are
different questions, and only the second one means the identifier exists.

Assignments are supplied out-of-band — never hardcoded, never inferred from an
internal KoreNet registry entry::

    KORE_IDENTIFIER_ASSIGNMENTS       JSON object mapping
        "<KIND>:<VALUE>" -> {"agency": "...", "reference": "...",
                             "assignedAtUtc": "..."}
    KORE_IDENTIFIER_ASSIGNMENTS_FILE  path to a JSON file of the same shape.

An assignment is accepted only when ``agency`` names a real numbering agency and
``reference`` is non-empty. An ``agency`` naming ourselves is rejected outright —
that is the defect this guard exists to stop.

Evidence can also come from a live lookup. ``KORE_IDENTIFIER_REGISTRY_ENABLED=true``
lets the guard ask :mod:`identifier_registry_connector` whether the identifier is
known to global reference data. Unset, no network call is ever attempted. A miss
supplies no evidence rather than asserting non-existence — a genuinely private
instrument may be absent — so the value stays INTERNAL_REFERENCE. An unreachable
registry raises rather than being read as a verdict.

This module never generates an identifier.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict

_KINDS = {"ISIN", "CUSIP", "CINS"}

# Naming ourselves as the assigning authority is the failure mode, not a source.
_SELF_ATTRIBUTION = {
    "KORENET",
    "KORE",
    "KORECHAIN",
    "KORENATION",
    "SELF",
    "INTERNAL",
    "LOCAL",
    "SIMULATED",
    "GENERATED",
    "SOVEREIGN",
}

# Agencies that actually assign these identifiers.
_ASSIGNING_AGENCIES = {
    "CUSIP GLOBAL SERVICES",
    "CGS",
    "ANNA",
    "WM DATENSERVICE",
    "SIX FINANCIAL INFORMATION",
    "EUROCLEAR FRANCE",
    "LONDON STOCK EXCHANGE",
    "JASDEC",
    "STRATE",
    "TMX",
}

# Shapes this repository is known to mint locally. Matching one is not proof of
# fabrication on its own, but it is never evidence of assignment.
_INTERNAL_SHAPES = (
    (re.compile(r"^KN[A-Z]{2}\d{2}[A-Z]\d{2}$"), "KoreNet 'KN' + country + serial"),
    (
        re.compile(r"^[A-Z]{2}TBL\d{5}[A-Z]\d$"),
        "KoreNet '<CC>TBL<serial>' T-bill scheme",
    ),
    (
        re.compile(r"^(?:US)?(?:CHAS|IRVT|BOFA|CITI|DEUT|BARC|HSBC)[A-Z]{2}\d+$"),
        "identifier built from a bank BIC",
    ),
)


class IdentifierProvenance(str, Enum):
    """How an identifier came to exist. Only one of these is a registration."""

    AGENCY_ASSIGNED = "AGENCY_ASSIGNED"
    INTERNAL_REFERENCE = "INTERNAL_REFERENCE"


class IdentifierAssignmentUnverifiedError(RuntimeError):
    """Raised when an identifier is treated as assigned without agency evidence."""


@dataclass(frozen=True)
class ProvenanceResult:
    """Read-only classification. ``assigned`` is never true without evidence."""

    kind: str
    value: str
    provenance: IdentifierProvenance
    agency: str | None = None
    reference: str | None = None
    note: str | None = None

    @property
    def assigned(self) -> bool:
        return self.provenance is IdentifierProvenance.AGENCY_ASSIGNED

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "value": self.value,
            "provenance": self.provenance.value,
            "agency": self.agency,
            "reference": self.reference,
            "note": self.note,
        }


def _load_assignments() -> Dict[str, Any]:
    """Load assignments from env JSON or an env-referenced file.

    Anything missing or malformed yields an empty mapping — never fail open.
    """
    raw = os.environ.get("KORE_IDENTIFIER_ASSIGNMENTS", "").strip()
    if not raw:
        path = os.environ.get("KORE_IDENTIFIER_ASSIGNMENTS_FILE", "").strip()
        if path and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    raw = fh.read()
            except OSError:
                return {}
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def internal_shape(value: str) -> str | None:
    """Name the locally-minted scheme this value matches, if any."""
    candidate = (value or "").strip().upper()
    for pattern, description in _INTERNAL_SHAPES:
        if pattern.match(candidate):
            return description
    return None


def _registry_enabled() -> bool:
    return os.environ.get("KORE_IDENTIFIER_REGISTRY_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def classify_identifier(kind: str, value: str) -> ProvenanceResult:
    """Classify without raising. Defaults to INTERNAL_REFERENCE."""
    kind_key = (kind or "").strip().upper()
    candidate = (value or "").strip().upper()
    if kind_key not in _KINDS:
        raise ValueError(f"unsupported identifier kind: {kind!r}")

    record = _load_assignments().get(f"{kind_key}:{candidate}")
    if not isinstance(record, dict):
        if _registry_enabled():
            # Imported here so the guard carries no dependency when lookups are off.
            from identifier_registry_connector import lookup

            found = lookup(kind_key, candidate)
            if found.known:
                return ProvenanceResult(
                    kind_key,
                    candidate,
                    IdentifierProvenance.AGENCY_ASSIGNED,
                    agency=found.source,
                    reference=f"{found.match_count} reference-data records",
                    note=found.name,
                )
            return ProvenanceResult(
                kind_key,
                candidate,
                IdentifierProvenance.INTERNAL_REFERENCE,
                note=f"not known to {found.source}: {found.detail}",
            )
        return ProvenanceResult(
            kind_key,
            candidate,
            IdentifierProvenance.INTERNAL_REFERENCE,
            note=internal_shape(candidate) or "no assignment evidence supplied",
        )

    agency = str(record.get("agency", "")).strip()
    reference = str(record.get("reference", "")).strip()
    agency_key = agency.upper()

    if not agency or not reference:
        return ProvenanceResult(
            kind_key,
            candidate,
            IdentifierProvenance.INTERNAL_REFERENCE,
            note="assignment record lacks agency or reference",
        )
    if agency_key in _SELF_ATTRIBUTION or agency_key.startswith("KORE"):
        return ProvenanceResult(
            kind_key,
            candidate,
            IdentifierProvenance.INTERNAL_REFERENCE,
            agency=agency,
            note="assigning agency names KoreNet; self-attribution is not assignment",
        )
    if agency_key not in _ASSIGNING_AGENCIES:
        return ProvenanceResult(
            kind_key,
            candidate,
            IdentifierProvenance.INTERNAL_REFERENCE,
            agency=agency,
            note=f"{agency!r} is not a recognised numbering agency",
        )

    return ProvenanceResult(
        kind_key,
        candidate,
        IdentifierProvenance.AGENCY_ASSIGNED,
        agency=agency,
        reference=reference,
    )


def require_agency_assigned_identifier(kind: str, value: str) -> ProvenanceResult:
    """Fail-closed assertion that a numbering agency assigned this identifier."""
    result = classify_identifier(kind, value)
    if not result.assigned:
        raise IdentifierAssignmentUnverifiedError(
            f"{result.kind} {result.value!r} is not evidenced as agency-assigned "
            f"({result.note}). A valid check digit is arithmetic, not registration. "
            "Supply KORE_IDENTIFIER_ASSIGNMENTS with the assigning agency and its "
            "reference, or record this value as an internal reference."
        )
    return result
