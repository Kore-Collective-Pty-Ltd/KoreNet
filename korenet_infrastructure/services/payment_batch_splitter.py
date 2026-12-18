"""Payment Batch Splitter - Round 28 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class BatchSplit:
    split_id: str = field(default_factory=lambda: f"BSP-{uuid.uuid4().hex[:10]}")
    original_batch_id: str = ""
    sub_batch_count: int = 0
    total_amount_zar: float = 0.0
    split_strategy: str = "EQUAL"
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"split_id": self.split_id, "original_batch_id": self.original_batch_id, "sub_batch_count": self.sub_batch_count, "total_amount_zar": self.total_amount_zar, "split_strategy": self.split_strategy, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBatchSplitter:
    """Manages payment batch splitter."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-batch-splitter", BatchSplit)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, original_batch_id: str = "", sub_batch_count: int = 0, total_amount_zar: float = 0.0, split_strategy: str = "", status: str = "", tenant_id: str = "") -> BatchSplit:
        item = BatchSplit(original_batch_id=original_batch_id, sub_batch_count=sub_batch_count, total_amount_zar=total_amount_zar, split_strategy=split_strategy, status=status, tenant_id=tenant_id)
        self._store[item.split_id] = item
        return item
    def get(self, split_id: str) -> Optional[BatchSplit]:
        return self._store.get(split_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[BatchSplit]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
