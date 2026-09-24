"""Tenant API Usage Tracker - Round 19 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class APIUsageRecord:
    record_id: str = field(default_factory=lambda: f"AUR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    endpoint: str = ""
    method: str = "GET"
    status_code: int = 200
    response_time_ms: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"record_id": self.record_id, "tenant_id": self.tenant_id, "endpoint": self.endpoint, "method": self.method, "status_code": self.status_code, "response_time_ms": self.response_time_ms, "created_at": self.created_at}

class TenantAPIUsageTracker:
    """Manages tenant api usage tracker."""
    def __init__(self) -> None:
        self._store: Dict[str, APIUsageRecord] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", endpoint: str = "", method: str = "", status_code: int = 0, response_time_ms: float = 0.0) -> APIUsageRecord:
        item = APIUsageRecord(tenant_id=tenant_id, endpoint=endpoint, method=method, status_code=status_code, response_time_ms=response_time_ms)
        self._store[item.record_id] = item
        return item
    def get(self, record_id: str) -> Optional[APIUsageRecord]:
        return self._store.get(record_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[APIUsageRecord]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
