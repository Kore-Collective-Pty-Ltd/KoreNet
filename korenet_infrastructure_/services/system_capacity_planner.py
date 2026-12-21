"""System Capacity Planner - Round 24 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CapacityPlan:
    plan_id: str = field(default_factory=lambda: f"SCP-{uuid.uuid4().hex[:10]}")
    resource_type: str = ""
    current_usage: float = 0.0
    max_capacity: float = 0.0
    projected_usage: float = 0.0
    recommendation: str = ""
    horizon_days: int = 30
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"plan_id": self.plan_id, "resource_type": self.resource_type, "current_usage": self.current_usage, "max_capacity": self.max_capacity, "projected_usage": self.projected_usage, "recommendation": self.recommendation, "horizon_days": self.horizon_days, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemCapacityPlanner:
    """Manages system capacity planner."""
    def __init__(self) -> None:
        self._store: Dict[str, CapacityPlan] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, resource_type: str = "", current_usage: float = 0.0, max_capacity: float = 0.0, projected_usage: float = 0.0, recommendation: str = "", horizon_days: int = 0, tenant_id: str = "") -> CapacityPlan:
        item = CapacityPlan(resource_type=resource_type, current_usage=current_usage, max_capacity=max_capacity, projected_usage=projected_usage, recommendation=recommendation, horizon_days=horizon_days, tenant_id=tenant_id)
        self._store[item.plan_id] = item
        return item
    def get(self, plan_id: str) -> Optional[CapacityPlan]:
        return self._store.get(plan_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CapacityPlan]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
