# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Split Engine - Round 16 Feature 4.
Split single payments across multiple beneficiaries.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class SplitStatus(Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"

class SplitType(Enum):
    PERCENTAGE = "PERCENTAGE"
    FIXED = "FIXED"
    REMAINDER = "REMAINDER"

@dataclass
class SplitRecipient:
    recipient_id: str = field(default_factory=lambda: f"SPR-{uuid.uuid4().hex[:10]}")
    name: str = ""
    account: str = ""
    bic: str = ""
    split_type: SplitType = SplitType.PERCENTAGE
    value: float = 0.0
    amount_zar: float = 0.0
    kore_id: str = ""
    status: str = "PENDING"
    def to_dict(self) -> Dict[str, Any]:
        return {"recipient_id": self.recipient_id, "name": self.name, "account": self.account, "bic": self.bic, "split_type": self.split_type.value, "value": self.value, "amount_zar": round(self.amount_zar, 2), "kore_id": self.kore_id, "status": self.status}

@dataclass
class SplitPayment:
    split_id: str = field(default_factory=lambda: f"SPL-{uuid.uuid4().hex[:10]}")
    source_kore_id: str = ""
    total_amount_zar: float = 0.0
    recipients: List[SplitRecipient] = field(default_factory=list)
    status: SplitStatus = SplitStatus.PENDING
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"split_id": self.split_id, "source_kore_id": self.source_kore_id, "total_amount_zar": round(self.total_amount_zar, 2), "recipient_count": len(self.recipients), "status": self.status.value, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentSplitEngine:
    """Split payments across multiple beneficiaries."""
    def __init__(self) -> None:
        self._splits: Dict[str, SplitPayment] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_split(self, total_amount_zar: float, recipients: List[Dict[str, Any]], source_kore_id: str = "", tenant_id: str = "") -> SplitPayment:
        split = SplitPayment(source_kore_id=source_kore_id or f"KID-SPL-{uuid.uuid4().hex[:8]}", total_amount_zar=total_amount_zar, tenant_id=tenant_id)
        remainder = total_amount_zar
        for r in recipients:
            st = SplitType(r.get("split_type", "PERCENTAGE"))
            value = float(r.get("value", 0))
            if st == SplitType.PERCENTAGE:
                amount = round(total_amount_zar * value / 100, 2)
            elif st == SplitType.FIXED:
                amount = round(value, 2)
            else:
                amount = 0
            remainder -= amount
            split.recipients.append(SplitRecipient(name=r.get("name", ""), account=r.get("account", ""), bic=r.get("bic", ""), split_type=st, value=value, amount_zar=amount))
        for rec in split.recipients:
            if rec.split_type == SplitType.REMAINDER:
                rec.amount_zar = round(remainder, 2)
        self._splits[split.split_id] = split
        return split

    def execute_split(self, split_id: str) -> SplitPayment:
        if split_id not in self._splits: raise ValueError(f"Split {split_id} not found")
        split = self._splits[split_id]
        split.status = SplitStatus.PROCESSING
        for rec in split.recipients:
            rec.kore_id = f"KID-SPR-{uuid.uuid4().hex[:8]}"
            rec.status = "NOT_EVIDENCED"
        split.status = SplitStatus.COMPLETED
        split.completed_at = datetime.now(timezone.utc).isoformat()
        return split

    def get_split(self, split_id: str) -> Optional[SplitPayment]:
        return self._splits.get(split_id)

    def list_splits(self, tenant_id: Optional[str] = None, status: Optional[str] = None) -> List[SplitPayment]:
        splits = list(self._splits.values())
        if tenant_id: splits = [s for s in splits if s.tenant_id == tenant_id]
        if status:
            try:
                st = SplitStatus(status)
                splits = [s for s in splits if s.status == st]
            except ValueError: pass
        return sorted(splits, key=lambda s: s.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._splits.values())
        return {"total_splits": len(all_s), "completed": sum(1 for s in all_s if s.status == SplitStatus.COMPLETED), "total_amount_zar": round(sum(s.total_amount_zar for s in all_s), 2), "total_recipients": sum(len(s.recipients) for s in all_s), "initialized_at": self._initialized_at}
