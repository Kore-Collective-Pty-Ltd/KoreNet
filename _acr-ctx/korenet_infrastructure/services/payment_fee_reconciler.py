"""Payment Fee Reconciler - Round 28 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class FeeReconciliation:
    reconciliation_id: str = field(default_factory=lambda: f"FRC-{uuid.uuid4().hex[:10]}")
    period: str = ""
    expected_fees_zar: float = 0.0
    actual_fees_zar: float = 0.0
    discrepancy_zar: float = 0.0
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"reconciliation_id": self.reconciliation_id, "period": self.period, "expected_fees_zar": self.expected_fees_zar, "actual_fees_zar": self.actual_fees_zar, "discrepancy_zar": self.discrepancy_zar, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentFeeReconciler:
    """Manages payment fee reconciler."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-fee-reconciler", FeeReconciliation)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, period: str = "", expected_fees_zar: float = 0.0, actual_fees_zar: float = 0.0, discrepancy_zar: float = 0.0, status: str = "", tenant_id: str = "") -> FeeReconciliation:
        item = FeeReconciliation(period=period, expected_fees_zar=expected_fees_zar, actual_fees_zar=actual_fees_zar, discrepancy_zar=discrepancy_zar, status=status, tenant_id=tenant_id)
        self._store[item.reconciliation_id] = item
        return item
    def get(self, reconciliation_id: str) -> Optional[FeeReconciliation]:
        return self._store.get(reconciliation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[FeeReconciliation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
