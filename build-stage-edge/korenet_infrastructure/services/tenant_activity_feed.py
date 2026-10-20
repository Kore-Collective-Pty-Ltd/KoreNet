"""Tenant Activity Feed - Round 25 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ActivityEvent:
    event_id: str = field(default_factory=lambda: f"TAF-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    event_type: str = ""
    actor: str = ""
    description: str = ""
    resource_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"event_id": self.event_id, "tenant_id": self.tenant_id, "event_type": self.event_type, "actor": self.actor, "description": self.description, "resource_id": self.resource_id, "metadata": self.metadata, "created_at": self.created_at}

class TenantActivityFeed:
    """Manages tenant activity feed."""
    def __init__(self) -> None:
        self._store: Dict[str, ActivityEvent] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", event_type: str = "", actor: str = "", description: str = "", resource_id: str = "", metadata: Optional[Dict] = None) -> ActivityEvent:
        item = ActivityEvent(tenant_id=tenant_id, event_type=event_type, actor=actor, description=description, resource_id=resource_id, metadata=metadata or {})
        self._store[item.event_id] = item
        return item
    def get(self, event_id: str) -> Optional[ActivityEvent]:
        return self._store.get(event_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ActivityEvent]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
