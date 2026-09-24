"""Tenant Geo Restriction - Round 30 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class GeoRestriction:
    restriction_id: str = field(default_factory=lambda: f"TGR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    allowed_countries: List[str] = field(default_factory=list)
    blocked_countries: List[str] = field(default_factory=list)
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"restriction_id": self.restriction_id, "tenant_id": self.tenant_id, "allowed_countries": self.allowed_countries, "blocked_countries": self.blocked_countries, "enabled": self.enabled, "created_at": self.created_at}

class TenantGeoRestriction:
    """Manages tenant geo restriction."""
    def __init__(self) -> None:
        self._store: Dict[str, GeoRestriction] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", allowed_countries: Optional[List] = None, blocked_countries: Optional[List] = None, enabled: bool = True) -> GeoRestriction:
        item = GeoRestriction(tenant_id=tenant_id, allowed_countries=allowed_countries or [], blocked_countries=blocked_countries or [], enabled=enabled)
        self._store[item.restriction_id] = item
        return item
    def get(self, restriction_id: str) -> Optional[GeoRestriction]:
        return self._store.get(restriction_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[GeoRestriction]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
