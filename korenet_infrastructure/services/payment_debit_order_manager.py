"""Payment Debit Order Manager - Round 22 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class DebitOrder:
    order_id: str = field(default_factory=lambda: f"DDO-{uuid.uuid4().hex[:10]}")
    mandate_ref: str = ""
    debtor_account: str = ""
    creditor_account: str = ""
    amount_zar: float = 0.0
    frequency: str = "MONTHLY"
    next_collection_date: str = ""
    status: str = "ACTIVE"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"order_id": self.order_id, "mandate_ref": self.mandate_ref, "debtor_account": self.debtor_account, "creditor_account": self.creditor_account, "amount_zar": self.amount_zar, "frequency": self.frequency, "next_collection_date": self.next_collection_date, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentDebitOrderManager:
    """Manages payment debit order manager."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-debit-order-manager", DebitOrder)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, mandate_ref: str = "", debtor_account: str = "", creditor_account: str = "", amount_zar: float = 0.0, frequency: str = "", next_collection_date: str = "", status: str = "", tenant_id: str = "") -> DebitOrder:
        item = DebitOrder(mandate_ref=mandate_ref, debtor_account=debtor_account, creditor_account=creditor_account, amount_zar=amount_zar, frequency=frequency, next_collection_date=next_collection_date, status=status, tenant_id=tenant_id)
        self._store[item.order_id] = item
        return item
    def get(self, order_id: str) -> Optional[DebitOrder]:
        return self._store.get(order_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[DebitOrder]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
