"""Tenant Sandbox Manager - Round 29 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SandboxEnvironment:
    sandbox_id: str = field(default_factory=lambda: f"TSM-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    environment_type: str = "DEVELOPMENT"
    active: bool = True
    api_key: str = field(default_factory=lambda: uuid.uuid4().hex)
    expires_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"sandbox_id": self.sandbox_id, "tenant_id": self.tenant_id, "environment_type": self.environment_type, "active": self.active, "api_key": self.api_key, "expires_at": self.expires_at, "created_at": self.created_at}

class TenantSandboxManager:
    """Manages tenant sandbox manager."""
    def __init__(self) -> None:
        self._store: Dict[str, SandboxEnvironment] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", environment_type: str = "", active: bool = True, api_key: str = "", expires_at: str = "") -> SandboxEnvironment:
        item = SandboxEnvironment(tenant_id=tenant_id, environment_type=environment_type, active=active, api_key=api_key, expires_at=expires_at)
        self._store[item.sandbox_id] = item
        return item
    def get(self, sandbox_id: str) -> Optional[SandboxEnvironment]:
        return self._store.get(sandbox_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SandboxEnvironment]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
