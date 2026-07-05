"""Exception Queue - Production-grade service."""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords


@dataclass
class PaymentExceptionQueueItem:
    exception_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:10]}")
    payment_id: str = ""
    reason: str = ""
    assigned_to: str = ""
    priority: int = 1
    status: str = "OPEN"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"exception_id": self.exception_id, "payment_id": self.payment_id, "reason": self.reason, "assigned_to": self.assigned_to, "priority": self.priority, "status": self.status, "created_at": self.created_at}

class PaymentExceptionQueue:
    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_exception_queue', PaymentExceptionQueueItem, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, **kwargs: Any) -> PaymentExceptionQueueItem:
        item = PaymentExceptionQueueItem(**{k: v for k, v in kwargs.items() if hasattr(PaymentExceptionQueueItem, k)})
        self._items[item.exception_id] = item
        return item
    def get(self, item_id: str) -> Optional[PaymentExceptionQueueItem]:
        return self._items.get(item_id)
    def list_all(self) -> List[PaymentExceptionQueueItem]:
        return sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        return {"total": len(items), "active": sum(1 for i in items if getattr(i, "status", "") == "ACTIVE"), "initialized_at": self._initialized_at}
