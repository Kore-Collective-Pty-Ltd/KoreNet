"""Tenant Session Manager - Round 27 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class TenantSession:
    session_id: str = field(default_factory=lambda: f"SES-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    user_id: str = ""
    ip_address: str = ""
    user_agent: str = ""
    active: bool = True
    expires_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"session_id": self.session_id, "tenant_id": self.tenant_id, "user_id": self.user_id, "ip_address": self.ip_address, "user_agent": self.user_agent, "active": self.active, "expires_at": self.expires_at, "created_at": self.created_at}

class TenantSessionManager:
    """Manages tenant session manager."""
    def __init__(self) -> None:
        self._store: Dict[str, TenantSession] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", user_id: str = "", ip_address: str = "", user_agent: str = "", active: bool = True, expires_at: str = "") -> TenantSession:
        item = TenantSession(tenant_id=tenant_id, user_id=user_id, ip_address=ip_address, user_agent=user_agent, active=active, expires_at=expires_at)
        self._store[item.session_id] = item
        return item
    def get(self, session_id: str) -> Optional[TenantSession]:
        return self._store.get(session_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[TenantSession]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
