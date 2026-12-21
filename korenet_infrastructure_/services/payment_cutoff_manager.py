"""Payment Cutoff Manager - Round 32 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CutoffSchedule:
    schedule_id: str = field(default_factory=lambda: f"PCF-{uuid.uuid4().hex[:10]}")
    rail: str = ""
    cutoff_time: str = ""
    timezone_str: str = "Africa/Johannesburg"
    active: bool = True
    next_cutoff: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"schedule_id": self.schedule_id, "rail": self.rail, "cutoff_time": self.cutoff_time, "timezone_str": self.timezone_str, "active": self.active, "next_cutoff": self.next_cutoff, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentCutoffManager:
    """Manages payment cutoff manager."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-cutoff-manager", CutoffSchedule)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, rail: str = "", cutoff_time: str = "", timezone_str: str = "", active: bool = True, next_cutoff: str = "", tenant_id: str = "") -> CutoffSchedule:
        item = CutoffSchedule(rail=rail, cutoff_time=cutoff_time, timezone_str=timezone_str, active=active, next_cutoff=next_cutoff, tenant_id=tenant_id)
        self._store[item.schedule_id] = item
        return item
    def get(self, schedule_id: str) -> Optional[CutoffSchedule]:
        return self._store.get(schedule_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CutoffSchedule]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
