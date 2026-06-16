"""API Health Monitor - Round 18 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class HealthCheck:
    check_id: str = field(default_factory=lambda: f"HCK-{uuid.uuid4().hex[:10]}")
    service_name: str = ""
    endpoint: str = ""
    status: str = "UNKNOWN"
    response_time_ms: float = 0.0
    error_message: str = ""
    consecutive_failures: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"check_id": self.check_id, "service_name": self.service_name, "endpoint": self.endpoint, "status": self.status, "response_time_ms": self.response_time_ms, "error_message": self.error_message, "consecutive_failures": self.consecutive_failures, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIHealthMonitor:
    """Manages api health monitor."""
    def __init__(self) -> None:
        self._store: Dict[str, HealthCheck] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, service_name: str = "", endpoint: str = "", status: str = "", response_time_ms: float = 0.0, error_message: str = "", consecutive_failures: int = 0, tenant_id: str = "") -> HealthCheck:
        item = HealthCheck(service_name=service_name, endpoint=endpoint, status=status, response_time_ms=response_time_ms, error_message=error_message, consecutive_failures=consecutive_failures, tenant_id=tenant_id)
        self._store[item.check_id] = item
        return item
    def get(self, check_id: str) -> Optional[HealthCheck]:
        return self._store.get(check_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[HealthCheck]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
