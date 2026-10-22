"""Tenant API Key Rotation - Round 28 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class APIKeyRotation:
    rotation_id: str = field(default_factory=lambda: f"AKR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    old_key_hash: str = ""
    new_key_hash: str = ""
    status: str = "PENDING"
    grace_period_hours: int = 24
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rotation_id": self.rotation_id, "tenant_id": self.tenant_id, "old_key_hash": self.old_key_hash, "new_key_hash": self.new_key_hash, "status": self.status, "grace_period_hours": self.grace_period_hours, "created_at": self.created_at}

class TenantAPIKeyRotation:
    """Manages tenant api key rotation."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("tenant-api-key-rotation", APIKeyRotation)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", old_key_hash: str = "", new_key_hash: str = "", status: str = "", grace_period_hours: int = 0) -> APIKeyRotation:
        item = APIKeyRotation(tenant_id=tenant_id, old_key_hash=old_key_hash, new_key_hash=new_key_hash, status=status, grace_period_hours=grace_period_hours)
        self._store[item.rotation_id] = item
        return item
    def get(self, rotation_id: str) -> Optional[APIKeyRotation]:
        return self._store.get(rotation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[APIKeyRotation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
