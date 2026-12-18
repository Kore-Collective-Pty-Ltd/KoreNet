"""Tenant Notification Preferences - Round 18 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class NotificationPreference:
    pref_id: str = field(default_factory=lambda: f"NPR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    channel: str = "EMAIL"
    event_types: List[str] = field(default_factory=list)
    enabled: bool = True
    destination: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"pref_id": self.pref_id, "tenant_id": self.tenant_id, "channel": self.channel, "event_types": self.event_types, "enabled": self.enabled, "destination": self.destination, "created_at": self.created_at}

class TenantNotificationPreferences:
    """Manages tenant notification preferences."""
    def __init__(self) -> None:
        self._store: Dict[str, NotificationPreference] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", channel: str = "", event_types: Optional[List] = None, enabled: bool = True, destination: str = "") -> NotificationPreference:
        item = NotificationPreference(tenant_id=tenant_id, channel=channel, event_types=event_types or [], enabled=enabled, destination=destination)
        self._store[item.pref_id] = item
        return item
    def get(self, pref_id: str) -> Optional[NotificationPreference]:
        return self._store.get(pref_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[NotificationPreference]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
