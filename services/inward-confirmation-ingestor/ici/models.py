"""Domain models for the Inward Confirmation Ingestor.

Pure dataclasses / enums — no I/O, fully unit-testable. Money is represented as
a string to preserve the exact decimal the bank sent (never float).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AckSource(str, Enum):
    """Where a captured confirmation came from. Never fabricated."""

    MT910 = "MT910"  # SWIFT Confirmation of Credit
    CAMT_054 = "camt.054"  # ISO 20022 Bank-to-Customer Credit Notification
    GPI = "gpi"  # SWIFT gpi Tracker pull


class BankRole(str, Enum):
    BENEFICIARY = "beneficiary"
    CORRESPONDENT = "correspondent"
    ACCOUNT_SERVICER = "account_servicer"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class InwardConfirmation:
    """A REAL inbound bank confirmation, correlated to our payment by UETR.

    ``bank_reference`` is the inward / account-servicer reference assigned BY the
    beneficiary or correspondent bank — the value that is missing on our
    unreconciled payments. It is never synthesised.
    """

    uetr: str
    bank_reference: str
    source: AckSource
    swift: Optional[str] = None
    bank_name: Optional[str] = None
    bank_role: BankRole = BankRole.UNKNOWN
    amount: Optional[str] = None  # exact decimal string
    currency: Optional[str] = None
    ack_status: Optional[str] = None  # e.g. gpi ACCC / ACSC, or CREDITED
    value_date: Optional[str] = None
    related_reference: Optional[str] = None  # MT910 field 21 / EndToEndId
    raw_payload_hash: Optional[str] = None
    captured_at: str = field(default_factory=_utcnow)
    evidence_ref: Optional[str] = None

    def evidence_dict(self) -> Dict[str, Any]:
        """Serialise in the shape the PCR ``EVIDENCE_SOURCE_URL`` consumes.

        PCR maps ``bankReference``/``reference`` -> bank_reference, plus
        ``source`` / ``evidenceRef`` / ``capturedAt``.
        """
        out: Dict[str, Any] = {
            "uetr": self.uetr,
            "bankReference": self.bank_reference,
            "source": self.source.value,
            "capturedAt": self.captured_at,
        }
        if self.evidence_ref:
            out["evidenceRef"] = self.evidence_ref
        if self.swift:
            out["swift"] = self.swift
        if self.bank_name:
            out["bankName"] = self.bank_name
        if self.ack_status:
            out["ackStatus"] = self.ack_status
        if self.amount:
            out["amount"] = self.amount
        if self.currency:
            out["currency"] = self.currency
        return out


def payload_hash(raw: str) -> str:
    """Stable SHA-256 of a raw inbound payload for tamper-evidence / idempotency."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
