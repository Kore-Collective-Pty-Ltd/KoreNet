"""Payment Standing Order Manager - Round 29 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class StandingOrder:
    order_id: str = field(default_factory=lambda: f"STO-{uuid.uuid4().hex[:10]}")
    debtor_account: str = ""
    creditor_account: str = ""
    amount_zar: float = 0.0
    frequency: str = "MONTHLY"
    next_execution: str = ""
    status: str = "ACTIVE"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"order_id": self.order_id, "debtor_account": self.debtor_account, "creditor_account": self.creditor_account, "amount_zar": self.amount_zar, "frequency": self.frequency, "next_execution": self.next_execution, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentStandingOrderManager:
    """Manages payment standing order manager."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-standing-order-manager", StandingOrder)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, debtor_account: str = "", creditor_account: str = "", amount_zar: float = 0.0, frequency: str = "", next_execution: str = "", status: str = "", tenant_id: str = "") -> StandingOrder:
        item = StandingOrder(debtor_account=debtor_account, creditor_account=creditor_account, amount_zar=amount_zar, frequency=frequency, next_execution=next_execution, status=status, tenant_id=tenant_id)
        self._store[item.order_id] = item
        return item
    def get(self, order_id: str) -> Optional[StandingOrder]:
        return self._store.get(order_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[StandingOrder]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
