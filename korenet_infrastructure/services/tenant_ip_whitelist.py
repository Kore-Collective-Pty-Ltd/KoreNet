"""Tenant IP Whitelist - Round 31 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class IPWhitelistEntry:
    entry_id: str = field(default_factory=lambda: f"TIW-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    ip_address: str = ""
    cidr: str = ""
    description: str = ""
    active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "tenant_id": self.tenant_id, "ip_address": self.ip_address, "cidr": self.cidr, "description": self.description, "active": self.active, "created_at": self.created_at}

class TenantIPWhitelist:
    """Manages tenant ip whitelist."""
    def __init__(self) -> None:
        self._store: Dict[str, IPWhitelistEntry] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", ip_address: str = "", cidr: str = "", description: str = "", active: bool = True) -> IPWhitelistEntry:
        item = IPWhitelistEntry(tenant_id=tenant_id, ip_address=ip_address, cidr=cidr, description=description, active=active)
        self._store[item.entry_id] = item
        return item
    def get(self, entry_id: str) -> Optional[IPWhitelistEntry]:
        return self._store.get(entry_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[IPWhitelistEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
