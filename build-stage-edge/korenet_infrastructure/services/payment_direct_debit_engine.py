"""Direct Debit Engine - Production-grade service."""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords


@dataclass
class PaymentDirectDebitRecord:
    debit_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:10]}")
    mandate_id: str = ""
    amount: float = 0.0
    collection_date: str = ""
    retry_count: int = 0
    status: str = "PENDING"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"debit_id": self.debit_id, "mandate_id": self.mandate_id, "amount": self.amount, "collection_date": self.collection_date, "retry_count": self.retry_count, "status": self.status, "created_at": self.created_at}

class PaymentDirectDebitEngine:
    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_direct_debit_engine', PaymentDirectDebitRecord, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, **kwargs: Any) -> PaymentDirectDebitRecord:
        item = PaymentDirectDebitRecord(**{k: v for k, v in kwargs.items() if hasattr(PaymentDirectDebitRecord, k)})
        self._items[item.debit_id] = item
        return item
    def get(self, item_id: str) -> Optional[PaymentDirectDebitRecord]:
        return self._items.get(item_id)
    def list_all(self) -> List[PaymentDirectDebitRecord]:
        return sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        return {"total": len(items), "active": sum(1 for i in items if getattr(i, "status", "") == "ACTIVE"), "initialized_at": self._initialized_at}
