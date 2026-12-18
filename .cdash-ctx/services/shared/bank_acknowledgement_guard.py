"""Fail-closed bank-acknowledgement guard — KoreNet anti-fabrication policy.

No KoreNet component may assert that a bank, SWIFT, an RTGS operator, or a
settlement counterparty ACKNOWLEDGED, CONFIRMED, SETTLED, or RELEASED a payment
unless the acknowledgement actually came FROM that counterparty and a verifiable
reference is supplied at runtime. Absent that, this guard RAISES and the caller
must abort. It never fabricates, "forces", or defaults an acknowledgement.

This is the enforcement point for the ``FORCED_POSITIVE`` / ``forced_ack`` /
``FORCED_CUSTOMER_RELEASE`` pattern, in which a function returns hardcoded
``"swift_ack": "POSITIVE"`` / ``"bank_ack": "POSITIVE"`` without performing any
I/O. Such a value is indistinguishable downstream from a genuine bank response,
so a reconciliation, dashboard, or evidence pack reading it will report a
settled payment that no bank ever confirmed.

An acknowledgement is a statement BY A COUNTERPARTY. It can therefore only be
supplied out-of-band — never hardcoded, never inferred from internal KoreNet
state (a ledger row, a vault pairing, an escrow status, or a "FORCE" flag is
NOT an acknowledgement):

    KORE_BANK_ACKNOWLEDGEMENTS       JSON object mapping
        "<COUNTERPARTY>:<PAYMENT_REF>" -> {"reference": "...", "source": "...",
                                            "channel": "...",
                                            "receivedAtUtc": "..."}
    KORE_BANK_ACKNOWLEDGEMENTS_FILE  path to a JSON file of the same shape.
    KORE_BANK_ACK_EVIDENCE_URL       inward-confirmation-ingestor evidence endpoint
        (e.g. http://inward-confirmation-ingestor.default/api/v1/evidence). Queried
        as ``?uetr=<payment_reference>``; satisfies the guard only when the ingestor
        has actually captured a genuine bank message for that payment.

An entry is accepted only when it carries a non-empty ``reference`` (the
counterparty's own reference, e.g. their SWIFT ACK/NAK reference, RTGS
settlement reference, or statement line ID), a non-empty ``source`` (who issued
it), and a ``channel`` naming how it was received. Providing nothing => fail
closed. ``channel`` must not name an internal KoreNet component.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

# Channels that describe KoreNet talking to itself. An acknowledgement arriving
# over one of these is our own assertion wearing a counterparty's name.
_INTERNAL_CHANNELS = {
    "KORENET_SENTINEL",
    "KORENET",
    "SENTINEL",
    "INTERNAL",
    "SIMULATED",
    "FORCED",
    "SELF",
    "LOCAL",
}

# The only ingestor sources that are an actual message FROM a bank (ici AckSource).
# Anything else it reports is not a counterparty statement.
_GENUINE_EVIDENCE_SOURCES = {"MT910", "CAMT.054", "GPI"}

_POSITIVE_TOKENS = {
    "POSITIVE",
    "ACKNOWLEDGED",
    "CONFIRMED",
    "SETTLED",
    "RELEASED",
    "ACCEPTED",
    "SUCCESS",
}


class BankAcknowledgementUnverifiedError(RuntimeError):
    """Raised when a bank/SWIFT/RTGS acknowledgement is asserted without a
    verifiable counterparty-issued reference (fail-closed)."""


def _load_acknowledgements() -> Dict[str, Any]:
    """Load acknowledgements from env JSON or an env-referenced JSON file.

    Returns an empty dict when nothing is configured (=> fail closed). Malformed
    configuration also yields an empty dict — we never fail *open*.
    """
    raw = os.environ.get("KORE_BANK_ACKNOWLEDGEMENTS", "").strip()
    if not raw:
        path = os.environ.get("KORE_BANK_ACKNOWLEDGEMENTS_FILE", "").strip()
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


def _fetch_captured_evidence(payment_reference: str) -> Optional[Dict[str, Any]]:
    """Ask the inward-confirmation-ingestor whether a real bank message arrived.

    The ingestor is capture-only: it holds a record only if a bank actually
    delivered an MT910/camt.054 over its HMAC-authenticated webhook, or a gpi
    Tracker pull returned one. A 404 means nothing was captured, which is a
    legitimate "no acknowledgement" and must stay fail-closed.

    Returns None on absence, timeout, transport failure, or any response we
    cannot fully validate — never a partial or assumed acknowledgement.
    """
    base = os.environ.get("KORE_BANK_ACK_EVIDENCE_URL", "").strip()
    if not base:
        return None
    try:
        timeout = float(os.environ.get("KORE_BANK_ACK_EVIDENCE_TIMEOUT_S", "5"))
    except ValueError:
        timeout = 5.0

    url = f"{base}?{urllib.parse.urlencode({'uetr': payment_reference})}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310
            if response.status != 200:
                return None
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return None
    if not isinstance(body, dict):
        return None

    reference = str(body.get("bankReference", "")).strip()
    source = str(body.get("source", "")).strip()
    if not reference or source.upper() not in _GENUINE_EVIDENCE_SOURCES:
        return None

    return {
        "reference": reference,
        # Prefer the bank's own identity; fall back to the message type.
        "source": str(body.get("bankName") or body.get("swift") or source).strip(),
        "channel": source,
        "receivedAtUtc": body.get("capturedAt"),
        "evidenceRef": body.get("evidenceRef"),
        "ackStatus": body.get("ackStatus"),
    }


def _acknowledgement_is_valid(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    reference = str(entry.get("reference", "")).strip()
    source = str(entry.get("source", "")).strip()
    channel = str(entry.get("channel", "")).strip()
    if not (reference and source and channel):
        return False
    # A counterparty acknowledgement cannot have been delivered by us.
    return channel.upper().replace("-", "_") not in _INTERNAL_CHANNELS


def require_verified_bank_acknowledgement(
    counterparty: str, payment_reference: str
) -> Dict[str, Any]:
    """Return the verified acknowledgement for ``counterparty``/``payment_reference``
    or raise.

    ``counterparty`` is the institution that must have acknowledged (e.g.
    "STANDARD_BANK", "SWIFT", "SAMOS"). ``payment_reference`` is the payment this
    acknowledgement belongs to (UETR, TRN, or KoreID). Raises
    BankAcknowledgementUnverifiedError (fail-closed) unless a valid
    acknowledgement is configured for this exact counterparty+payment.
    """
    counterparty_key = str(counterparty or "").strip().upper()
    payment_key = str(payment_reference or "").strip()
    if not counterparty_key or not payment_key:
        raise BankAcknowledgementUnverifiedError(
            "Bank acknowledgement requires both a counterparty and a payment "
            f"reference (got counterparty={counterparty!r}, "
            f"payment_reference={payment_reference!r})."
        )

    key = f"{counterparty_key}:{payment_key}"
    entry = _load_acknowledgements().get(key)
    if not _acknowledgement_is_valid(entry):
        # Nothing supplied out-of-band: ask the ingestor whether a real bank
        # message for this payment was actually captured.
        entry = _fetch_captured_evidence(payment_key)
    if not _acknowledgement_is_valid(entry):
        raise BankAcknowledgementUnverifiedError(
            f"No verified {counterparty_key} acknowledgement for {payment_key}. "
            "An acknowledgement is a statement BY the counterparty and cannot be "
            "generated locally. Supply the counterparty-issued reference via "
            f'KORE_BANK_ACKNOWLEDGEMENTS["{key}"] with non-empty "reference", '
            '"source" and "channel" (channel must not be an internal KoreNet '
            "component), or configure KORE_BANK_ACK_EVIDENCE_URL so a genuine "
            "captured MT910/camt.054/gpi confirmation can satisfy it. Refusing "
            "to assert an unconfirmed settlement."
        )
    return dict(entry)  # type: ignore[arg-type]


def assert_not_fabricated_status(status: Any, field_name: str) -> None:
    """Reject a positive settlement token that carries no counterparty evidence.

    Use at the point a status is about to be written into an artifact, so a
    hardcoded "POSITIVE"/"ACKNOWLEDGED" cannot reach a results file or evidence
    pack without having passed require_verified_bank_acknowledgement first.
    """
    token = str(status or "").strip().upper()
    if token in _POSITIVE_TOKENS:
        raise BankAcknowledgementUnverifiedError(
            f"{field_name}={status!r} asserts a counterparty outcome. Obtain it "
            "via require_verified_bank_acknowledgement() so it carries a real "
            "reference, source and channel — never assign it as a literal."
        )
