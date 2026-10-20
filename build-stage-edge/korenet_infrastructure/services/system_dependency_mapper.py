"""System Dependency Mapper - Round 26 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ServiceDependency:
    dependency_id: str = field(default_factory=lambda: f"SDM-{uuid.uuid4().hex[:10]}")
    source_service: str = ""
    target_service: str = ""
    dependency_type: str = "REQUIRED"
    healthy: bool = True
    circular_detected: bool = False
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"dependency_id": self.dependency_id, "source_service": self.source_service, "target_service": self.target_service, "dependency_type": self.dependency_type, "healthy": self.healthy, "circular_detected": self.circular_detected, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemDependencyMapper:
    """Manages system dependency mapper."""
    def __init__(self) -> None:
        self._store: Dict[str, ServiceDependency] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, source_service: str = "", target_service: str = "", dependency_type: str = "", healthy: bool = True, circular_detected: bool = False, tenant_id: str = "") -> ServiceDependency:
        item = ServiceDependency(source_service=source_service, target_service=target_service, dependency_type=dependency_type, healthy=healthy, circular_detected=circular_detected, tenant_id=tenant_id)
        self._store[item.dependency_id] = item
        return item
    def get(self, dependency_id: str) -> Optional[ServiceDependency]:
        return self._store.get(dependency_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ServiceDependency]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
