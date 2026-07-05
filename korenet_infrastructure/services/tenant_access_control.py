"""Tenant Access Control - Round 19 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class AccessRole:
    role_id: str = field(default_factory=lambda: f"ROL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    permissions: List[str] = field(default_factory=list)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"role_id": self.role_id, "name": self.name, "permissions": self.permissions, "tenant_id": self.tenant_id, "created_at": self.created_at}

class TenantAccessControl:
    """Manages tenant access control."""
    def __init__(self) -> None:
        self._store: Dict[str, AccessRole] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", permissions: Optional[List] = None, tenant_id: str = "") -> AccessRole:
        item = AccessRole(name=name, permissions=permissions or [], tenant_id=tenant_id)
        self._store[item.role_id] = item
        return item
    def get(self, role_id: str) -> Optional[AccessRole]:
        return self._store.get(role_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[AccessRole]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
