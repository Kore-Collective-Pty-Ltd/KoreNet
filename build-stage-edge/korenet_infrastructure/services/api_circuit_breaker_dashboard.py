"""API Circuit Breaker Dashboard - Round 20 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CircuitBreakerState:
    breaker_id: str = field(default_factory=lambda: f"CBD-{uuid.uuid4().hex[:10]}")
    service_name: str = ""
    state: str = "CLOSED"
    failure_count: int = 0
    success_count: int = 0
    last_failure_at: str = ""
    threshold: int = 5
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"breaker_id": self.breaker_id, "service_name": self.service_name, "state": self.state, "failure_count": self.failure_count, "success_count": self.success_count, "last_failure_at": self.last_failure_at, "threshold": self.threshold, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APICircuitBreakerDashboard:
    """Manages api circuit breaker dashboard."""
    def __init__(self) -> None:
        self._store: Dict[str, CircuitBreakerState] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, service_name: str = "", state: str = "", failure_count: int = 0, success_count: int = 0, last_failure_at: str = "", threshold: int = 0, tenant_id: str = "") -> CircuitBreakerState:
        item = CircuitBreakerState(service_name=service_name, state=state, failure_count=failure_count, success_count=success_count, last_failure_at=last_failure_at, threshold=threshold, tenant_id=tenant_id)
        self._store[item.breaker_id] = item
        return item
    def get(self, breaker_id: str) -> Optional[CircuitBreakerState]:
        return self._store.get(breaker_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CircuitBreakerState]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
