"""Payment Reconciliation Dashboard - Round 30 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ReconciliationSummary:
    summary_id: str = field(default_factory=lambda: f"PRD-{uuid.uuid4().hex[:10]}")
    period: str = ""
    total_transactions: int = 0
    matched: int = 0
    unmatched: int = 0
    discrepancy_zar: float = 0.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"summary_id": self.summary_id, "period": self.period, "total_transactions": self.total_transactions, "matched": self.matched, "unmatched": self.unmatched, "discrepancy_zar": self.discrepancy_zar, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentReconciliationDashboard:
    """Manages payment reconciliation dashboard."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-reconciliation-dashboard", ReconciliationSummary)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, period: str = "", total_transactions: int = 0, matched: int = 0, unmatched: int = 0, discrepancy_zar: float = 0.0, tenant_id: str = "") -> ReconciliationSummary:
        item = ReconciliationSummary(period=period, total_transactions=total_transactions, matched=matched, unmatched=unmatched, discrepancy_zar=discrepancy_zar, tenant_id=tenant_id)
        self._store[item.summary_id] = item
        return item
    def get(self, summary_id: str) -> Optional[ReconciliationSummary]:
        return self._store.get(summary_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ReconciliationSummary]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
