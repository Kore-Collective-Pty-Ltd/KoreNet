"""Tenant White-Label Config - Round 22 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class WhiteLabelConfig:
    config_id: str = field(default_factory=lambda: f"WLC-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    brand_name: str = ""
    logo_url: str = ""
    primary_color: str = "#1A73E8"
    secondary_color: str = "#FFFFFF"
    custom_domain: str = ""
    active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"config_id": self.config_id, "tenant_id": self.tenant_id, "brand_name": self.brand_name, "logo_url": self.logo_url, "primary_color": self.primary_color, "secondary_color": self.secondary_color, "custom_domain": self.custom_domain, "active": self.active, "created_at": self.created_at}

class TenantWhiteLabelConfig:
    """Manages tenant white-label config."""
    def __init__(self) -> None:
        self._store: Dict[str, WhiteLabelConfig] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", brand_name: str = "", logo_url: str = "", primary_color: str = "", secondary_color: str = "", custom_domain: str = "", active: bool = True) -> WhiteLabelConfig:
        item = WhiteLabelConfig(tenant_id=tenant_id, brand_name=brand_name, logo_url=logo_url, primary_color=primary_color, secondary_color=secondary_color, custom_domain=custom_domain, active=active)
        self._store[item.config_id] = item
        return item
    def get(self, config_id: str) -> Optional[WhiteLabelConfig]:
        return self._store.get(config_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[WhiteLabelConfig]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
