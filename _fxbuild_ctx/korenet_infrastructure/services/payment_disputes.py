"""
Payment Dispute Resolution — Round 9 Feature 3.

Dispute lifecycle management, evidence collection, chargeback processing,
resolution workflows, and arbitration escalation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class DisputeStatus(Enum):
    OPENED = "OPENED"
    UNDER_REVIEW = "UNDER_REVIEW"
    EVIDENCE_REQUESTED = "EVIDENCE_REQUESTED"
    EVIDENCE_SUBMITTED = "EVIDENCE_SUBMITTED"
    ESCALATED = "ESCALATED"
    RESOLVED_MERCHANT = "RESOLVED_MERCHANT"
    RESOLVED_CUSTOMER = "RESOLVED_CUSTOMER"
    CLOSED = "CLOSED"
    ARBITRATION = "ARBITRATION"


class DisputeReason(Enum):
    UNAUTHORIZED = "UNAUTHORIZED"
    DUPLICATE = "DUPLICATE"
    NOT_RECEIVED = "NOT_RECEIVED"
    DEFECTIVE = "DEFECTIVE"
    INCORRECT_AMOUNT = "INCORRECT_AMOUNT"
    FRAUD = "FRAUD"
    OTHER = "OTHER"


class EvidenceType(Enum):
    RECEIPT = "RECEIPT"
    SHIPPING_PROOF = "SHIPPING_PROOF"
    COMMUNICATION = "COMMUNICATION"
    REFUND_POLICY = "REFUND_POLICY"
    BANK_STATEMENT = "BANK_STATEMENT"
    OTHER = "OTHER"


@dataclass
class Dispute:
    dispute_id: str
    transaction_id: str
    kore_id: str
    amount_zar: float
    reason: DisputeReason
    status: DisputeStatus = DisputeStatus.OPENED
    description: str = ""
    customer_id: str = ""
    merchant_id: str = ""
    evidence_items: List[Dict[str, Any]] = field(default_factory=list)
    resolution_notes: str = ""
    resolved_amount_zar: float = 0.0
    opened_at: str = ""
    updated_at: str = ""
    resolved_at: str = ""
    escalated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dispute_id": self.dispute_id,
            "transaction_id": self.transaction_id,
            "kore_id": self.kore_id,
            "amount_zar": self.amount_zar,
            "reason": self.reason.value,
            "status": self.status.value,
            "description": self.description,
            "customer_id": self.customer_id,
            "merchant_id": self.merchant_id,
            "evidence_count": len(self.evidence_items),
            "resolution_notes": self.resolution_notes,
            "resolved_amount_zar": self.resolved_amount_zar,
            "opened_at": self.opened_at,
            "updated_at": self.updated_at,
            "resolved_at": self.resolved_at,
            "escalated_at": self.escalated_at,
        }


class PaymentDisputeManager:
    """Manages payment dispute lifecycle, evidence, and resolution."""

    def __init__(self) -> None:
        self._disputes: Dict[str, Dispute] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def open_dispute(
        self,
        transaction_id: str,
        kore_id: str,
        amount_zar: float,
        reason: str,
        description: str = "",
        customer_id: str = "",
        merchant_id: str = "",
    ) -> Dispute:
        did = f"DSP-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        dispute = Dispute(
            dispute_id=did,
            transaction_id=transaction_id,
            kore_id=kore_id,
            amount_zar=amount_zar,
            reason=DisputeReason(reason),
            description=description,
            customer_id=customer_id,
            merchant_id=merchant_id,
            opened_at=now,
            updated_at=now,
        )
        self._disputes[did] = dispute
        return dispute

    def submit_evidence(
        self,
        dispute_id: str,
        evidence_type: str,
        description: str = "",
        submitted_by: str = "",
    ) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        dispute = self._disputes[dispute_id]
        now = datetime.now(timezone.utc).isoformat()
        dispute.evidence_items.append({
            "evidence_id": f"EVD-{uuid.uuid4().hex[:8]}",
            "evidence_type": EvidenceType(evidence_type).value,
            "description": description,
            "submitted_by": submitted_by,
            "submitted_at": now,
        })
        dispute.status = DisputeStatus.EVIDENCE_SUBMITTED
        dispute.updated_at = now
        return dispute

    def review_dispute(self, dispute_id: str) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        dispute = self._disputes[dispute_id]
        dispute.status = DisputeStatus.UNDER_REVIEW
        dispute.updated_at = datetime.now(timezone.utc).isoformat()
        return dispute

    def escalate_dispute(self, dispute_id: str) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        dispute = self._disputes[dispute_id]
        now = datetime.now(timezone.utc).isoformat()
        dispute.status = DisputeStatus.ESCALATED
        dispute.escalated_at = now
        dispute.updated_at = now
        return dispute

    def resolve_dispute(
        self,
        dispute_id: str,
        resolution: str,
        resolved_amount_zar: float = 0.0,
        notes: str = "",
    ) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        dispute = self._disputes[dispute_id]
        now = datetime.now(timezone.utc).isoformat()
        if resolution in ("MERCHANT", "RESOLVED_MERCHANT"):
            dispute.status = DisputeStatus.RESOLVED_MERCHANT
        elif resolution in ("CUSTOMER", "RESOLVED_CUSTOMER"):
            dispute.status = DisputeStatus.RESOLVED_CUSTOMER
        else:
            dispute.status = DisputeStatus.CLOSED
        dispute.resolved_amount_zar = resolved_amount_zar
        dispute.resolution_notes = notes
        dispute.resolved_at = now
        dispute.updated_at = now
        return dispute

    def close_dispute(self, dispute_id: str) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        dispute = self._disputes[dispute_id]
        dispute.status = DisputeStatus.CLOSED
        dispute.updated_at = datetime.now(timezone.utc).isoformat()
        return dispute

    def get_dispute(self, dispute_id: str) -> Dispute:
        if dispute_id not in self._disputes:
            raise ValueError(f"Dispute {dispute_id} not found")
        return self._disputes[dispute_id]

    def list_disputes(
        self,
        status: Optional[str] = None,
        customer_id: Optional[str] = None,
    ) -> List[Dispute]:
        disputes = list(self._disputes.values())
        if status:
            disputes = [d for d in disputes if d.status.value == status]
        if customer_id:
            disputes = [d for d in disputes if d.customer_id == customer_id]
        return disputes

    def get_dashboard(self) -> Dict[str, Any]:
        disputes = list(self._disputes.values())
        total_amount = sum(d.amount_zar for d in disputes)
        resolved = [d for d in disputes if d.status in (
            DisputeStatus.RESOLVED_MERCHANT,
            DisputeStatus.RESOLVED_CUSTOMER,
            DisputeStatus.CLOSED,
        )]
        return {
            "total_disputes": len(disputes),
            "opened": sum(1 for d in disputes if d.status == DisputeStatus.OPENED),
            "under_review": sum(1 for d in disputes if d.status == DisputeStatus.UNDER_REVIEW),
            "escalated": sum(1 for d in disputes if d.status == DisputeStatus.ESCALATED),
            "resolved": len(resolved),
            "total_disputed_amount_zar": total_amount,
            "total_resolved_amount_zar": sum(d.resolved_amount_zar for d in resolved),
            "avg_evidence_per_dispute": round(sum(len(d.evidence_items) for d in disputes) / max(len(disputes), 1), 1),
            "initialized_at": self._initialized_at,
        }
