"""Tenant Cost Allocator - Round 26 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CostAllocation:
    allocation_id: str = field(default_factory=lambda: f"TCA-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    resource_type: str = ""
    usage_amount: float = 0.0
    cost_zar: float = 0.0
    period: str = ""
    status: str = "CALCULATED"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"allocation_id": self.allocation_id, "tenant_id": self.tenant_id, "resource_type": self.resource_type, "usage_amount": self.usage_amount, "cost_zar": self.cost_zar, "period": self.period, "status": self.status, "created_at": self.created_at}

class TenantCostAllocator:
    """Manages tenant cost allocator."""
    def __init__(self) -> None:
        self._store: Dict[str, CostAllocation] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", resource_type: str = "", usage_amount: float = 0.0, cost_zar: float = 0.0, period: str = "", status: str = "") -> CostAllocation:
        item = CostAllocation(tenant_id=tenant_id, resource_type=resource_type, usage_amount=usage_amount, cost_zar=cost_zar, period=period, status=status)
        self._store[item.allocation_id] = item
        return item
    def get(self, allocation_id: str) -> Optional[CostAllocation]:
        return self._store.get(allocation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CostAllocation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
