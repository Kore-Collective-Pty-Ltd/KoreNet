"""System Health Aggregator - Round 31 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ServiceHealth:
    health_id: str = field(default_factory=lambda: f"SHA-{uuid.uuid4().hex[:10]}")
    service_name: str = ""
    status: str = "HEALTHY"
    uptime_percent: float = 100.0
    error_rate: float = 0.0
    avg_latency_ms: float = 0.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"health_id": self.health_id, "service_name": self.service_name, "status": self.status, "uptime_percent": self.uptime_percent, "error_rate": self.error_rate, "avg_latency_ms": self.avg_latency_ms, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemHealthAggregator:
    """Manages system health aggregator."""
    def __init__(self) -> None:
        self._store: Dict[str, ServiceHealth] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, service_name: str = "", status: str = "", uptime_percent: float = 0.0, error_rate: float = 0.0, avg_latency_ms: float = 0.0, tenant_id: str = "") -> ServiceHealth:
        item = ServiceHealth(service_name=service_name, status=status, uptime_percent=uptime_percent, error_rate=error_rate, avg_latency_ms=avg_latency_ms, tenant_id=tenant_id)
        self._store[item.health_id] = item
        return item
    def get(self, health_id: str) -> Optional[ServiceHealth]:
        return self._store.get(health_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ServiceHealth]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
