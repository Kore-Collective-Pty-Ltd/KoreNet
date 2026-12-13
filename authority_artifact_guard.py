#!/usr/bin/env python3
"""Fail-closed authority-artifact guard — KoreNet anti-fabrication policy.

No KoreNet component may assert that an artifact was issued by an EXTERNAL
authority — a card-network membership licence (Mastercard/Visa/Amex/UnionPay/
Discover), a banking-regulatory licence (FCA/ECB/FSCA/PCI), an ASN allocation
(RIR) or a SWIFT BIC — unless a VERIFIABLE issuer-side reference is supplied at
runtime. Absent that, this guard RAISES and the caller must abort. It never
fabricates, defaults, or infers an issuer confirmation.

This is the G-P0-018 enforcement point. The sibling guards cover adjacent
surfaces: ``services/shared/custody_registration_guard.py`` (external CSD
registration), ``services/shared/identifier_provenance_guard.py`` (ISIN/CUSIP/
CINS agency assignment). This module covers authority claims that are neither
securities identifiers nor custody registrations.

Verifiable confirmations are provided out-of-band via the environment — never
hardcoded, never inferred from internal KoreNet state::

    KORE_AUTHORITY_CONFIRMATIONS      JSON object mapping
        "<SUBJECT>" -> {"reference": "...", "source": "...",
                          "confirmedAtUtc": "..."}
    KORE_AUTHORITY_CONFIRMATIONS_FILE path to a JSON file of the same shape.

``<SUBJECT>`` is the artifact identity being asserted, e.g.
``card-network-license:MASTERCARD``, ``regulatory-license:FSCA``,
``ap-number:KORENET``, ``swift-bic:KORENET``.

A confirmation is accepted only when it carries a non-empty ``reference``
(where the issuer's record can be checked) AND a non-empty ``source`` naming
the confirming party. A ``source`` that names KoreNet itself is rejected — an
internal self-assertion is exactly the defect this guard exists to stop.
Providing nothing => fail closed for every subject.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Iterable


class AuthorityArtifactUnverifiedError(RuntimeError):
    """Raised when an authority-issued artifact is asserted without a
    verifiable issuer-side confirmation reference (fail-closed)."""


_SELF_ATTRIBUTION = re.compile(r"kore(net|one|chain|nation|dex|pay|id)?", re.IGNORECASE)


def _load_confirmations() -> Dict[str, Any]:
    """Load confirmations from env JSON or an env-referenced JSON file.

    Returns an empty dict when nothing is configured (=> fail closed). Malformed
    configuration also yields an empty dict — we never fail *open*.
    """
    raw = os.environ.get("KORE_AUTHORITY_CONFIRMATIONS", "").strip()
    if not raw:
        path = os.environ.get("KORE_AUTHORITY_CONFIRMATIONS_FILE", "").strip()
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


def _is_self_sourced(source: str) -> bool:
    return bool(_SELF_ATTRIBUTION.search(source or ""))


def missing_confirmations(subjects: Iterable[str]) -> list[str]:
    """Return the subjects lacking a verifiable issuer-side confirmation.

    A subject is satisfied only by a confirmation with a non-empty
    ``reference`` and a non-empty, non-self ``source``.
    """
    confirmations = _load_confirmations()
    missing: list[str] = []
    for subject in subjects:
        entry = confirmations.get(subject)
        if not isinstance(entry, dict):
            missing.append(subject)
            continue
        reference = str(entry.get("reference") or "").strip()
        source = str(entry.get("source") or "").strip()
        if not reference or not source or _is_self_sourced(source):
            missing.append(subject)
    return missing


def require_authority_confirmations(subjects: Iterable[str]) -> None:
    """Fail closed unless every subject carries a verifiable confirmation."""
    subjects = list(subjects)
    missing = missing_confirmations(subjects)
    if missing:
        raise AuthorityArtifactUnverifiedError(
            "authority artifact(s) asserted without a verifiable issuer-side "
            "confirmation: "
            + ", ".join(sorted(missing))
            + ". Supply KORE_AUTHORITY_CONFIRMATIONS (or "
            "KORE_AUTHORITY_CONFIRMATIONS_FILE) mapping each subject to "
            '{"reference": ..., "source": ...} where source names the external '
            "issuer or registry, not KoreNet."
        )
