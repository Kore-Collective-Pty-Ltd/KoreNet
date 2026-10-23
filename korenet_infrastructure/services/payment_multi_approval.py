"""Payment Multi-Approval - Round 30 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ApprovalRequest:
    approval_id: str = field(default_factory=lambda: f"PMA-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    required_approvals: int = 2
    current_approvals: int = 0
    approvers: List[str] = field(default_factory=list)
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"approval_id": self.approval_id, "kore_id": self.kore_id, "required_approvals": self.required_approvals, "current_approvals": self.current_approvals, "approvers": self.approvers, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentMultiApproval:
    """Manages payment multi-approval."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-multi-approval", ApprovalRequest)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", required_approvals: int = 0, current_approvals: int = 0, approvers: Optional[List] = None, status: str = "", tenant_id: str = "") -> ApprovalRequest:
        item = ApprovalRequest(kore_id=kore_id, required_approvals=required_approvals, current_approvals=current_approvals, approvers=approvers or [], status=status, tenant_id=tenant_id)
        self._store[item.approval_id] = item
        return item
    def get(self, approval_id: str) -> Optional[ApprovalRequest]:
        return self._store.get(approval_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ApprovalRequest]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
