"""Payment Priority Queue - Round 33 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PriorityQueueItem:
    item_id: str = field(default_factory=lambda: f"PPQ-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    priority: int = 5
    queue_name: str = ""
    status: str = "QUEUED"
    enqueued_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"item_id": self.item_id, "kore_id": self.kore_id, "priority": self.priority, "queue_name": self.queue_name, "status": self.status, "enqueued_at": self.enqueued_at, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentPriorityQueue:
    """Manages payment priority queue."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-priority-queue", PriorityQueueItem)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", priority: int = 0, queue_name: str = "", status: str = "", enqueued_at: str = "", tenant_id: str = "") -> PriorityQueueItem:
        item = PriorityQueueItem(kore_id=kore_id, priority=priority, queue_name=queue_name, status=status, enqueued_at=enqueued_at, tenant_id=tenant_id)
        self._store[item.item_id] = item
        return item
    def get(self, item_id: str) -> Optional[PriorityQueueItem]:
        return self._store.get(item_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PriorityQueueItem]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
