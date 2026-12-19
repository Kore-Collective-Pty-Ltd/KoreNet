"""Payment Aging Tracker - Round 19 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentAge:
    tracking_id: str = field(default_factory=lambda: f"PAG-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    initiated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    settled_at: str = ""
    sla_hours: float = 24.0
    current_age_hours: float = 0.0
    breached: bool = False
    rail: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"tracking_id": self.tracking_id, "kore_id": self.kore_id, "initiated_at": self.initiated_at, "settled_at": self.settled_at, "sla_hours": self.sla_hours, "current_age_hours": self.current_age_hours, "breached": self.breached, "rail": self.rail, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentAgingTracker:
    """Manages payment aging tracker."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-aging-tracker", PaymentAge)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", initiated_at: str = "", settled_at: str = "", sla_hours: float = 0.0, current_age_hours: float = 0.0, breached: bool = False, rail: str = "", tenant_id: str = "") -> PaymentAge:
        item = PaymentAge(kore_id=kore_id, initiated_at=initiated_at, settled_at=settled_at, sla_hours=sla_hours, current_age_hours=current_age_hours, breached=breached, rail=rail, tenant_id=tenant_id)
        self._store[item.tracking_id] = item
        return item
    def get(self, tracking_id: str) -> Optional[PaymentAge]:
        return self._store.get(tracking_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentAge]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
