"""API Rate Plan Manager - Round 33 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class RatePlan:
    plan_id: str = field(default_factory=lambda: f"RPM-{uuid.uuid4().hex[:10]}")
    name: str = ""
    tier: str = "STANDARD"
    requests_per_minute: int = 100
    requests_per_day: int = 10000
    burst_limit: int = 200
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"plan_id": self.plan_id, "name": self.name, "tier": self.tier, "requests_per_minute": self.requests_per_minute, "requests_per_day": self.requests_per_day, "burst_limit": self.burst_limit, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIRatePlanManager:
    """Manages api rate plan manager."""
    def __init__(self) -> None:
        self._store: Dict[str, RatePlan] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", tier: str = "", requests_per_minute: int = 0, requests_per_day: int = 0, burst_limit: int = 0, tenant_id: str = "") -> RatePlan:
        item = RatePlan(name=name, tier=tier, requests_per_minute=requests_per_minute, requests_per_day=requests_per_day, burst_limit=burst_limit, tenant_id=tenant_id)
        self._store[item.plan_id] = item
        return item
    def get(self, plan_id: str) -> Optional[RatePlan]:
        return self._store.get(plan_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[RatePlan]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
