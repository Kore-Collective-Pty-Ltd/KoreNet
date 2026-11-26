"""Payment Velocity Limiter - Round 27 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class VelocityLimit:
    limit_id: str = field(default_factory=lambda: f"VEL-{uuid.uuid4().hex[:10]}")
    entity_id: str = ""
    entity_type: str = "TENANT"
    max_count: int = 100
    window_minutes: int = 60
    current_count: int = 0
    breached: bool = False
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"limit_id": self.limit_id, "entity_id": self.entity_id, "entity_type": self.entity_type, "max_count": self.max_count, "window_minutes": self.window_minutes, "current_count": self.current_count, "breached": self.breached, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentVelocityLimiter:
    """Manages payment velocity limiter."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-velocity-limiter", VelocityLimit)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, entity_id: str = "", entity_type: str = "", max_count: int = 0, window_minutes: int = 0, current_count: int = 0, breached: bool = False, tenant_id: str = "") -> VelocityLimit:
        item = VelocityLimit(entity_id=entity_id, entity_type=entity_type, max_count=max_count, window_minutes=window_minutes, current_count=current_count, breached=breached, tenant_id=tenant_id)
        self._store[item.limit_id] = item
        return item
    def get(self, limit_id: str) -> Optional[VelocityLimit]:
        return self._store.get(limit_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[VelocityLimit]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
