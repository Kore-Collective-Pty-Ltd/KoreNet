# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Refund Engine - Round 17 Feature 3.
Automated refund processing with partial/full refund support.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class RefundStatus(Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"

class RefundType(Enum):
    FULL = "FULL"
    PARTIAL = "PARTIAL"

@dataclass
class RefundRequest:
    refund_id: str = field(default_factory=lambda: f"RFD-{uuid.uuid4().hex[:10]}")
    original_kore_id: str = ""
    refund_type: RefundType = RefundType.FULL
    original_amount_zar: float = 0.0
    refund_amount_zar: float = 0.0
    reason: str = ""
    status: RefundStatus = RefundStatus.PENDING
    refund_kore_id: str = ""
    requestor: str = ""
    approver: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    approved_at: str = ""
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"refund_id": self.refund_id, "original_kore_id": self.original_kore_id, "refund_type": self.refund_type.value, "original_amount_zar": round(self.original_amount_zar, 2), "refund_amount_zar": round(self.refund_amount_zar, 2), "reason": self.reason, "status": self.status.value, "refund_kore_id": self.refund_kore_id, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentRefundEngine:
    """Automated refund processing."""
    def __init__(self) -> None:
        self._refunds: Dict[str, RefundRequest] = {}
        self._payment_refunds: Dict[str, List[str]] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_refund(self, original_kore_id: str, original_amount_zar: float, refund_amount_zar: Optional[float] = None, reason: str = "", requestor: str = "", tenant_id: str = "") -> RefundRequest:
        amount = refund_amount_zar if refund_amount_zar is not None else original_amount_zar
        existing = self._payment_refunds.get(original_kore_id, [])
        already_refunded = sum(self._refunds[rid].refund_amount_zar for rid in existing if self._refunds[rid].status in (RefundStatus.COMPLETED, RefundStatus.PROCESSING, RefundStatus.APPROVED))
        if already_refunded + amount > original_amount_zar:
            raise ValueError(f"Total refund R{already_refunded + amount:.2f} exceeds original R{original_amount_zar:.2f}")
        refund_type = RefundType.FULL if abs(amount - original_amount_zar) < 0.01 else RefundType.PARTIAL
        refund = RefundRequest(original_kore_id=original_kore_id, refund_type=refund_type, original_amount_zar=original_amount_zar, refund_amount_zar=amount, reason=reason, requestor=requestor, tenant_id=tenant_id)
        self._refunds[refund.refund_id] = refund
        if original_kore_id not in self._payment_refunds: self._payment_refunds[original_kore_id] = []
        self._payment_refunds[original_kore_id].append(refund.refund_id)
        return refund

    def approve_refund(self, refund_id: str, approver: str) -> RefundRequest:
        if refund_id not in self._refunds: raise ValueError(f"Refund {refund_id} not found")
        r = self._refunds[refund_id]
        r.status = RefundStatus.APPROVED
        r.approver = approver
        r.approved_at = datetime.now(timezone.utc).isoformat()
        return r

    def process_refund(self, refund_id: str) -> RefundRequest:
        if refund_id not in self._refunds: raise ValueError(f"Refund {refund_id} not found")
        r = self._refunds[refund_id]
        if r.status != RefundStatus.APPROVED: raise ValueError(f"Refund must be approved first, is {r.status.value}")
        r.status = RefundStatus.PROCESSING
        r.refund_kore_id = f"KID-RFD-{uuid.uuid4().hex[:8]}"
        r.status = RefundStatus.COMPLETED
        r.completed_at = datetime.now(timezone.utc).isoformat()
        return r

    def reject_refund(self, refund_id: str, reason: str = "") -> RefundRequest:
        if refund_id not in self._refunds: raise ValueError(f"Refund {refund_id} not found")
        self._refunds[refund_id].status = RefundStatus.REJECTED
        if reason: self._refunds[refund_id].reason = reason
        return self._refunds[refund_id]

    def get_refund(self, refund_id: str) -> Optional[RefundRequest]:
        return self._refunds.get(refund_id)

    def get_refunds_for_payment(self, kore_id: str) -> List[RefundRequest]:
        refund_ids = self._payment_refunds.get(kore_id, [])
        return [self._refunds[rid] for rid in refund_ids if rid in self._refunds]

    def list_refunds(self, status: Optional[str] = None, tenant_id: Optional[str] = None) -> List[RefundRequest]:
        refunds = list(self._refunds.values())
        if status:
            try:
                s = RefundStatus(status)
                refunds = [r for r in refunds if r.status == s]
            except ValueError: pass
        if tenant_id: refunds = [r for r in refunds if r.tenant_id == tenant_id]
        return sorted(refunds, key=lambda r: r.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._refunds.values())
        return {"total_refunds": len(all_r), "pending": sum(1 for r in all_r if r.status == RefundStatus.PENDING), "completed": sum(1 for r in all_r if r.status == RefundStatus.COMPLETED), "rejected": sum(1 for r in all_r if r.status == RefundStatus.REJECTED), "total_refunded_zar": round(sum(r.refund_amount_zar for r in all_r if r.status == RefundStatus.COMPLETED), 2), "initialized_at": self._initialized_at}
