"""Domain models for the Payment Confirmation Reconciler.

Pure dataclasses / enums — no I/O, fully unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RequestType(str, Enum):
    """What a bank is asking this service to return for a transaction."""

    CONFIRMATION = "confirmation"  # payment confirmation / inward reference / ACK
    CREDIT_LINE = "credit_line"  # the credit line backing the transaction (read-only)
    M1_TOKENS = "m1_tokens"  # the M1 tokens for the transaction (read-only)


class ConfirmationStatus(str, Enum):
    """Honest outcome of a lookup. Nothing is ever fabricated."""

    CONFIRMED = "CONFIRMED"  # real captured evidence exists
    PENDING = "PENDING"  # dispatched, awaiting bank ACK, within window
    UNCONFIRMED = "UNCONFIRMED"  # no evidence and past the escalation window
    NOT_FOUND = "NOT_FOUND"  # no such transaction known to us
    UNAVAILABLE = "UNAVAILABLE"  # backend not configured/reachable (fail-closed)


# Statuses that mean "we could not prove it" — never returned as success.
NON_SUCCESS = {
    ConfirmationStatus.PENDING,
    ConfirmationStatus.UNCONFIRMED,
    ConfirmationStatus.NOT_FOUND,
    ConfirmationStatus.UNAVAILABLE,
}


@dataclass(frozen=True)
class PendingPayment:
    """A payment awaiting a real bank confirmation."""

    uetr: str
    trn: Optional[str] = None
    kore_id: Optional[str] = None
    beneficiary_bic: Optional[str] = None
    amount: Optional[str] = None  # string to preserve exact decimal representation
    currency: Optional[str] = None
    dispatched_at: Optional[str] = None
    age_minutes: Optional[int] = None
    source: str = "unknown"
    # Same-bank book-transfer evidence fields (owner-approved rule 2026-12-06:
    # for routes whose sender and beneficiary institution are the same, the
    # internal ledger posting IS the destination-booking evidence — no external
    # rail message exists for an intra-institution movement).
    sender_bic: Optional[str] = None
    gl_posted: Optional[bool] = None
    posted_at: Optional[str] = None
    settlement_reference: Optional[str] = None


@dataclass(frozen=True)
class ConfirmationEvidence:
    """Real, captured evidence of a bank confirmation. Never synthesised.

    ``evidence_class`` is the canonical payment_truth EvidenceClass label
    (see ``pcr/truth_labels.py``) — what class of evidence this IS. It is
    never ``beneficiary_credit``/``end_to_end``: PCR holds no registered
    instruction to match against.
    """

    uetr: str
    bank_reference: str  # the inward/account-servicer reference assigned BY the bank
    source: str  # e.g. gpi:ACCC, MT910, camt.054, statement, ENV_ACK
    captured_at: str = field(default_factory=_utcnow)
    evidence_ref: Optional[str] = None  # pointer to the stored evidence artifact
    evidence_class: Optional[str] = None  # canonical EvidenceClass label or None


@dataclass(frozen=True)
class RequestOutcome:
    """Result of a bank request for confirmation / credit line / M1 tokens."""

    request_type: RequestType
    uetr: str
    status: ConfirmationStatus
    correlation_id: str
    detail: Optional[str] = None
    bank_reference: Optional[str] = None
    evidence_source: Optional[str] = None
    # Canonical payment_truth EvidenceClass label for the evidence behind a
    # CONFIRMED verdict (None for PENDING/UNCONFIRMED/NOT_FOUND/UNAVAILABLE —
    # those carry no evidence at all). Never beneficiary_credit/end_to_end.
    canonical_evidence_class: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
    lick_signature: Optional[str] = None
    timestamp: str = field(default_factory=_utcnow)

    @property
    def is_success(self) -> bool:
        return self.status == ConfirmationStatus.CONFIRMED

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "requestType": self.request_type.value,
            "uetr": self.uetr,
            "status": self.status.value,
            "correlationId": self.correlation_id,
            "timestamp": self.timestamp,
        }
        if self.detail:
            out["detail"] = self.detail
        if self.bank_reference:
            out["bankReference"] = self.bank_reference
        if self.evidence_source:
            out["evidenceSource"] = self.evidence_source
        if self.canonical_evidence_class:
            out["canonicalEvidenceClass"] = self.canonical_evidence_class
        if self.data:
            out["data"] = self.data
        if self.lick_signature:
            out["lickSignature"] = self.lick_signature
        return out


@dataclass
class ReconcileResult:
    """Aggregate result of a reconciliation sweep."""

    scanned: int = 0
    confirmed: int = 0
    pending: int = 0
    escalated: int = 0
    transmitted: int = 0
    outcomes: List[RequestOutcome] = field(default_factory=list)
    started_at: str = field(default_factory=_utcnow)
    finished_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scanned": self.scanned,
            "confirmed": self.confirmed,
            "pending": self.pending,
            "escalated": self.escalated,
            "transmitted": self.transmitted,
            "startedAt": self.started_at,
            "finishedAt": self.finished_at or _utcnow(),
        }
