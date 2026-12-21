"""Fail-closed custody-registration guard — KoreNet anti-fabrication policy.

No KoreNet component may assert that an instrument is REGISTERED / held / listed
/ "globally searchable" with an EXTERNAL Central Securities Depository
(Euroclear, Clearstream, DTC/DTCC) unless a VERIFIABLE external confirmation
reference is supplied at runtime. Absent that, this guard RAISES and the caller
must abort. It never fabricates, "forces", or defaults a registration status.

This is the single enforcement point for follow-up #3 (gating the hardcoded
``FORCE_REGISTERED`` / ``REGISTERED`` custody assertions). A generator that wants
to emit a custody-registration status MUST first pass this guard.

Verifiable confirmations are provided out-of-band via the environment — never
hardcoded, never inferred from internal KoreNet state:

    KORE_CUSTODY_CONFIRMATIONS      JSON object mapping
        "<SYSTEM>:<INSTRUMENT_ID>" -> {"reference": "...", "source": "...",
                                        "confirmedAtUtc": "..."}
    KORE_CUSTODY_CONFIRMATIONS_FILE path to a JSON file of the same shape.

A confirmation is accepted only when it carries a non-empty ``reference`` AND a
non-empty ``source`` (who confirmed it). Providing nothing => fail closed for
every system. The guard NEVER treats an internal KoreNet registry entry, a
vault pairing, or a "FORCE" flag as a confirmation.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

_EXTERNAL_CSDS = {"EUROCLEAR", "CLEARSTREAM", "DTC", "DTCC"}


class CustodyRegistrationUnverifiedError(RuntimeError):
    """Raised when a custody-registration status is asserted without a
    verifiable external confirmation reference (fail-closed)."""


def _load_confirmations() -> Dict[str, Any]:
    """Load confirmations from env JSON or an env-referenced JSON file.

    Returns an empty dict when nothing is configured (=> fail closed). Malformed
    configuration also yields an empty dict — we never fail *open*.
    """
    raw = os.environ.get("KORE_CUSTODY_CONFIRMATIONS", "").strip()
    if not raw:
        path = os.environ.get("KORE_CUSTODY_CONFIRMATIONS_FILE", "").strip()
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


def _confirmation_is_valid(entry: Any) -> bool:
    return (
        isinstance(entry, dict)
        and bool(str(entry.get("reference", "")).strip())
        and bool(str(entry.get("source", "")).strip())
    )


def require_verified_custody_registration(
    system: str, instrument_id: str
) -> Dict[str, Any]:
    """Return the verified confirmation for ``system``/``instrument_id`` or raise.

    ``system`` is an external CSD name (euroclear/clearstream/dtc). Raises
    CustodyRegistrationUnverifiedError (fail-closed) unless a valid confirmation
    (non-empty reference + source) is configured for this exact system+instrument.
    """
    sys_norm = (system or "").strip().upper()
    inst = (instrument_id or "").strip()
    if sys_norm not in _EXTERNAL_CSDS:
        raise CustodyRegistrationUnverifiedError(
            f"unknown external CSD '{system}' — cannot assert registration"
        )
    if not inst:
        raise CustodyRegistrationUnverifiedError(
            f"{sys_norm}: instrument_id is required to verify a registration"
        )

    confirmations = _load_confirmations()
    entry = confirmations.get(f"{sys_norm}:{inst}")
    if not _confirmation_is_valid(entry):
        raise CustodyRegistrationUnverifiedError(
            f"{sys_norm} registration for '{inst}' is NOT verified — refusing to "
            f"assert a custody-registration status. Supply a verifiable external "
            f'confirmation via KORE_CUSTODY_CONFIRMATIONS["{sys_norm}:{inst}"] '
            f"= {{'reference': <CSD confirmation ref>, 'source': <who confirmed>}}. "
            f"Internal KoreNet registry state / vault pairings / FORCE flags are "
            f"NOT confirmations."
        )
    return dict(entry)


def is_custody_registration_verified(system: str, instrument_id: str) -> bool:
    """Non-raising variant: True only when a valid confirmation exists."""
    try:
        require_verified_custody_registration(system, instrument_id)
        return True
    except CustodyRegistrationUnverifiedError:
        return False
