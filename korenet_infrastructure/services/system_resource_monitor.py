"""System Resource Monitor - Round 32 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ResourceMetric:
    metric_id: str = field(default_factory=lambda: f"SRM-{uuid.uuid4().hex[:10]}")
    resource_type: str = ""
    current_value: float = 0.0
    max_value: float = 0.0
    utilization_percent: float = 0.0
    alert_threshold: float = 80.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"metric_id": self.metric_id, "resource_type": self.resource_type, "current_value": self.current_value, "max_value": self.max_value, "utilization_percent": self.utilization_percent, "alert_threshold": self.alert_threshold, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemResourceMonitor:
    """Manages system resource monitor."""
    def __init__(self) -> None:
        self._store: Dict[str, ResourceMetric] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, resource_type: str = "", current_value: float = 0.0, max_value: float = 0.0, utilization_percent: float = 0.0, alert_threshold: float = 0.0, tenant_id: str = "") -> ResourceMetric:
        item = ResourceMetric(resource_type=resource_type, current_value=current_value, max_value=max_value, utilization_percent=utilization_percent, alert_threshold=alert_threshold, tenant_id=tenant_id)
        self._store[item.metric_id] = item
        return item
    def get(self, metric_id: str) -> Optional[ResourceMetric]:
        return self._store.get(metric_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ResourceMetric]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
