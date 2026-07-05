"""Tenant SSO Manager - Round 34 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SSOConfig:
    config_id: str = field(default_factory=lambda: f"SSO-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    provider: str = "SAML"
    idp_url: str = ""
    certificate: str = ""
    enabled: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"config_id": self.config_id, "tenant_id": self.tenant_id, "provider": self.provider, "idp_url": self.idp_url, "certificate": self.certificate, "enabled": self.enabled, "created_at": self.created_at}

class TenantSSOManager:
    """Manages tenant sso manager."""
    def __init__(self) -> None:
        self._store: Dict[str, SSOConfig] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", provider: str = "", idp_url: str = "", certificate: str = "", enabled: bool = False) -> SSOConfig:
        item = SSOConfig(tenant_id=tenant_id, provider=provider, idp_url=idp_url, certificate=certificate, enabled=enabled)
        self._store[item.config_id] = item
        return item
    def get(self, config_id: str) -> Optional[SSOConfig]:
        return self._store.get(config_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SSOConfig]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
