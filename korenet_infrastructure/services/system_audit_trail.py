"""System Audit Trail - Round 30 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class AuditTrailEntry:
    entry_id: str = field(default_factory=lambda: f"SAT-{uuid.uuid4().hex[:10]}")
    action: str = ""
    actor: str = ""
    resource: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "action": self.action, "actor": self.actor, "resource": self.resource, "details": self.details, "ip_address": self.ip_address, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemAuditTrail:
    """Manages system audit trail."""
    def __init__(self) -> None:
        self._store: Dict[str, AuditTrailEntry] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, action: str = "", actor: str = "", resource: str = "", details: Optional[Dict] = None, ip_address: str = "", tenant_id: str = "") -> AuditTrailEntry:
        item = AuditTrailEntry(action=action, actor=actor, resource=resource, details=details or {}, ip_address=ip_address, tenant_id=tenant_id)
        self._store[item.entry_id] = item
        return item
    def get(self, entry_id: str) -> Optional[AuditTrailEntry]:
        return self._store.get(entry_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[AuditTrailEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
