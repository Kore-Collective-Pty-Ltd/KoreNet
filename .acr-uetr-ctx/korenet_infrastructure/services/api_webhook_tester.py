"""API Webhook Tester - Round 30 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class WebhookTest:
    test_id: str = field(default_factory=lambda: f"AWT-{uuid.uuid4().hex[:10]}")
    webhook_url: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    response_status: int = 0
    response_time_ms: float = 0.0
    success: bool = False
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"test_id": self.test_id, "webhook_url": self.webhook_url, "payload": self.payload, "response_status": self.response_status, "response_time_ms": self.response_time_ms, "success": self.success, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIWebhookTester:
    """Manages api webhook tester."""
    def __init__(self) -> None:
        self._store: Dict[str, WebhookTest] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, webhook_url: str = "", payload: Optional[Dict] = None, response_status: int = 0, response_time_ms: float = 0.0, success: bool = False, tenant_id: str = "") -> WebhookTest:
        item = WebhookTest(webhook_url=webhook_url, payload=payload or {}, response_status=response_status, response_time_ms=response_time_ms, success=success, tenant_id=tenant_id)
        self._store[item.test_id] = item
        return item
    def get(self, test_id: str) -> Optional[WebhookTest]:
        return self._store.get(test_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[WebhookTest]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
