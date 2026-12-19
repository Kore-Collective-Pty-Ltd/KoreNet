"""Dynamic Fee Schedule - Round 20 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class FeeSchedule:
    schedule_id: str = field(default_factory=lambda: f"FEE-{uuid.uuid4().hex[:10]}")
    name: str = ""
    rail: str = ""
    base_fee_zar: float = 0.0
    percentage_fee: float = 0.0
    min_fee_zar: float = 0.0
    max_fee_zar: float = 0.0
    tier: str = "STANDARD"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"schedule_id": self.schedule_id, "name": self.name, "rail": self.rail, "base_fee_zar": self.base_fee_zar, "percentage_fee": self.percentage_fee, "min_fee_zar": self.min_fee_zar, "max_fee_zar": self.max_fee_zar, "tier": self.tier, "tenant_id": self.tenant_id, "created_at": self.created_at}

class DynamicFeeSchedule:
    """Manages dynamic fee schedule."""
    def __init__(self) -> None:
        self._store: Dict[str, FeeSchedule] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", rail: str = "", base_fee_zar: float = 0.0, percentage_fee: float = 0.0, min_fee_zar: float = 0.0, max_fee_zar: float = 0.0, tier: str = "", tenant_id: str = "") -> FeeSchedule:
        item = FeeSchedule(name=name, rail=rail, base_fee_zar=base_fee_zar, percentage_fee=percentage_fee, min_fee_zar=min_fee_zar, max_fee_zar=max_fee_zar, tier=tier, tenant_id=tenant_id)
        self._store[item.schedule_id] = item
        return item
    def get(self, schedule_id: str) -> Optional[FeeSchedule]:
        return self._store.get(schedule_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[FeeSchedule]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
