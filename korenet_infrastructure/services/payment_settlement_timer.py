"""Payment Settlement Timer - Round 20 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SettlementTimer:
    timer_id: str = field(default_factory=lambda: f"STM-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    deadline: str = ""
    remaining_seconds: float = 0.0
    breached: bool = False
    rail: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"timer_id": self.timer_id, "kore_id": self.kore_id, "deadline": self.deadline, "remaining_seconds": self.remaining_seconds, "breached": self.breached, "rail": self.rail, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentSettlementTimer:
    """Manages payment settlement timer."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-settlement-timer", SettlementTimer)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", deadline: str = "", remaining_seconds: float = 0.0, breached: bool = False, rail: str = "", tenant_id: str = "") -> SettlementTimer:
        item = SettlementTimer(kore_id=kore_id, deadline=deadline, remaining_seconds=remaining_seconds, breached=breached, rail=rail, tenant_id=tenant_id)
        self._store[item.timer_id] = item
        return item
    def get(self, timer_id: str) -> Optional[SettlementTimer]:
        return self._store.get(timer_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SettlementTimer]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
