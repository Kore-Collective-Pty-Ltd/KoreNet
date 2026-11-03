"""API Performance Profiler - Round 23 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class EndpointProfile:
    profile_id: str = field(default_factory=lambda: f"APP-{uuid.uuid4().hex[:10]}")
    endpoint: str = ""
    method: str = "GET"
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    total_calls: int = 0
    error_rate: float = 0.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"profile_id": self.profile_id, "endpoint": self.endpoint, "method": self.method, "p50_ms": self.p50_ms, "p95_ms": self.p95_ms, "p99_ms": self.p99_ms, "total_calls": self.total_calls, "error_rate": self.error_rate, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIPerformanceProfiler:
    """Manages api performance profiler."""
    def __init__(self) -> None:
        self._store: Dict[str, EndpointProfile] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, endpoint: str = "", method: str = "", p50_ms: float = 0.0, p95_ms: float = 0.0, p99_ms: float = 0.0, total_calls: int = 0, error_rate: float = 0.0, tenant_id: str = "") -> EndpointProfile:
        item = EndpointProfile(endpoint=endpoint, method=method, p50_ms=p50_ms, p95_ms=p95_ms, p99_ms=p99_ms, total_calls=total_calls, error_rate=error_rate, tenant_id=tenant_id)
        self._store[item.profile_id] = item
        return item
    def get(self, profile_id: str) -> Optional[EndpointProfile]:
        return self._store.get(profile_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[EndpointProfile]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
