"""API Feature Toggle - Round 31 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class FeatureToggle:
    toggle_id: str = field(default_factory=lambda: f"AFT-{uuid.uuid4().hex[:10]}")
    feature_name: str = ""
    enabled: bool = False
    rollout_percentage: int = 0
    allowed_tenants: List[str] = field(default_factory=list)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"toggle_id": self.toggle_id, "feature_name": self.feature_name, "enabled": self.enabled, "rollout_percentage": self.rollout_percentage, "allowed_tenants": self.allowed_tenants, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIFeatureToggle:
    """Manages api feature toggle."""
    def __init__(self) -> None:
        self._store: Dict[str, FeatureToggle] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, feature_name: str = "", enabled: bool = False, rollout_percentage: int = 0, allowed_tenants: Optional[List] = None, tenant_id: str = "") -> FeatureToggle:
        item = FeatureToggle(feature_name=feature_name, enabled=enabled, rollout_percentage=rollout_percentage, allowed_tenants=allowed_tenants or [], tenant_id=tenant_id)
        self._store[item.toggle_id] = item
        return item
    def get(self, toggle_id: str) -> Optional[FeatureToggle]:
        return self._store.get(toggle_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[FeatureToggle]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
