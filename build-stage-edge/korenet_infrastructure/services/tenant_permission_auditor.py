"""Tenant Permission Auditor - Round 25 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PermissionAudit:
    audit_id: str = field(default_factory=lambda: f"TPA-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    user_id: str = ""
    permission: str = ""
    used: bool = False
    last_used_at: str = ""
    over_privileged: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"audit_id": self.audit_id, "tenant_id": self.tenant_id, "user_id": self.user_id, "permission": self.permission, "used": self.used, "last_used_at": self.last_used_at, "over_privileged": self.over_privileged, "created_at": self.created_at}

class TenantPermissionAuditor:
    """Manages tenant permission auditor."""
    def __init__(self) -> None:
        self._store: Dict[str, PermissionAudit] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", user_id: str = "", permission: str = "", used: bool = False, last_used_at: str = "", over_privileged: bool = False) -> PermissionAudit:
        item = PermissionAudit(tenant_id=tenant_id, user_id=user_id, permission=permission, used=used, last_used_at=last_used_at, over_privileged=over_privileged)
        self._store[item.audit_id] = item
        return item
    def get(self, audit_id: str) -> Optional[PermissionAudit]:
        return self._store.get(audit_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PermissionAudit]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
