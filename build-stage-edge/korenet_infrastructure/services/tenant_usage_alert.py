"""Tenant Usage Alert - Round 32 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class UsageAlert:
    alert_id: str = field(default_factory=lambda: f"TUA-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    metric: str = ""
    threshold: float = 0.0
    current_value: float = 0.0
    breached: bool = False
    acknowledged: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"alert_id": self.alert_id, "tenant_id": self.tenant_id, "metric": self.metric, "threshold": self.threshold, "current_value": self.current_value, "breached": self.breached, "acknowledged": self.acknowledged, "created_at": self.created_at}

class TenantUsageAlert:
    """Manages tenant usage alert."""
    def __init__(self) -> None:
        self._store: Dict[str, UsageAlert] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", metric: str = "", threshold: float = 0.0, current_value: float = 0.0, breached: bool = False, acknowledged: bool = False) -> UsageAlert:
        item = UsageAlert(tenant_id=tenant_id, metric=metric, threshold=threshold, current_value=current_value, breached=breached, acknowledged=acknowledged)
        self._store[item.alert_id] = item
        return item
    def get(self, alert_id: str) -> Optional[UsageAlert]:
        return self._store.get(alert_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[UsageAlert]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
