"""Payment Instruction Queue - Round 34 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class InstructionQueueItem:
    item_id: str = field(default_factory=lambda: f"PIQ-{uuid.uuid4().hex[:10]}")
    instruction_id: str = ""
    rail: str = ""
    priority: int = 5
    status: str = "QUEUED"
    retry_count: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"item_id": self.item_id, "instruction_id": self.instruction_id, "rail": self.rail, "priority": self.priority, "status": self.status, "retry_count": self.retry_count, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentInstructionQueue:
    """Manages payment instruction queue."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-instruction-queue", InstructionQueueItem)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, instruction_id: str = "", rail: str = "", priority: int = 0, status: str = "", retry_count: int = 0, tenant_id: str = "") -> InstructionQueueItem:
        item = InstructionQueueItem(instruction_id=instruction_id, rail=rail, priority=priority, status=status, retry_count=retry_count, tenant_id=tenant_id)
        self._store[item.item_id] = item
        return item
    def get(self, item_id: str) -> Optional[InstructionQueueItem]:
        return self._store.get(item_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[InstructionQueueItem]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
