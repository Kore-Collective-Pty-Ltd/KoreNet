"""Tenant Webhook Replay - Round 35 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class WebhookReplay:
    replay_id: str = field(default_factory=lambda: f"TWR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    original_event_id: str = ""
    webhook_url: str = ""
    status: str = "PENDING"
    replayed_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"replay_id": self.replay_id, "tenant_id": self.tenant_id, "original_event_id": self.original_event_id, "webhook_url": self.webhook_url, "status": self.status, "replayed_at": self.replayed_at, "created_at": self.created_at}

class TenantWebhookReplay:
    """Manages tenant webhook replay."""
    def __init__(self) -> None:
        self._store: Dict[str, WebhookReplay] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", original_event_id: str = "", webhook_url: str = "", status: str = "", replayed_at: str = "") -> WebhookReplay:
        item = WebhookReplay(tenant_id=tenant_id, original_event_id=original_event_id, webhook_url=webhook_url, status=status, replayed_at=replayed_at)
        self._store[item.replay_id] = item
        return item
    def get(self, replay_id: str) -> Optional[WebhookReplay]:
        return self._store.get(replay_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[WebhookReplay]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
