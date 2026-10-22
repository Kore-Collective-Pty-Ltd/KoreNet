"""Payment Clearing Window - Round 31 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ClearingWindow:
    window_id: str = field(default_factory=lambda: f"PCW-{uuid.uuid4().hex[:10]}")
    window_name: str = ""
    opens_at: str = ""
    closes_at: str = ""
    status: str = "CLOSED"
    transactions_count: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"window_id": self.window_id, "window_name": self.window_name, "opens_at": self.opens_at, "closes_at": self.closes_at, "status": self.status, "transactions_count": self.transactions_count, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentClearingWindow:
    """Manages payment clearing window."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-clearing-window", ClearingWindow)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, window_name: str = "", opens_at: str = "", closes_at: str = "", status: str = "", transactions_count: int = 0, tenant_id: str = "") -> ClearingWindow:
        item = ClearingWindow(window_name=window_name, opens_at=opens_at, closes_at=closes_at, status=status, transactions_count=transactions_count, tenant_id=tenant_id)
        self._store[item.window_id] = item
        return item
    def get(self, window_id: str) -> Optional[ClearingWindow]:
        return self._store.get(window_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ClearingWindow]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
