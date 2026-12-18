"""Mandate Registry - Production-grade service."""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords


@dataclass
class PaymentMandateRegistryItem:
    mandate_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:10]}")
    debtor_account: str = ""
    creditor_id: str = ""
    max_amount: float = 0.0
    frequency: str = "MONTHLY"
    status: str = "ACTIVE"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"mandate_id": self.mandate_id, "debtor_account": self.debtor_account, "creditor_id": self.creditor_id, "max_amount": self.max_amount, "frequency": self.frequency, "status": self.status, "created_at": self.created_at}

class PaymentMandateRegistry:
    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_mandate_registry', PaymentMandateRegistryItem, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, **kwargs: Any) -> PaymentMandateRegistryItem:
        item = PaymentMandateRegistryItem(**{k: v for k, v in kwargs.items() if hasattr(PaymentMandateRegistryItem, k)})
        self._items[item.mandate_id] = item
        return item
    def get(self, item_id: str) -> Optional[PaymentMandateRegistryItem]:
        return self._items.get(item_id)
    def list_all(self) -> List[PaymentMandateRegistryItem]:
        return sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        return {"total": len(items), "active": sum(1 for i in items if getattr(i, "status", "") == "ACTIVE"), "initialized_at": self._initialized_at}
