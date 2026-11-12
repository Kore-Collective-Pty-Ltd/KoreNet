"""Tenant Webhook Health - Round 22 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class WebhookHealthStatus:
    health_id: str = field(default_factory=lambda: f"TWH-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    endpoint_url: str = ""
    status: str = "HEALTHY"
    consecutive_failures: int = 0
    last_success_at: str = ""
    last_failure_at: str = ""
    avg_response_ms: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"health_id": self.health_id, "tenant_id": self.tenant_id, "endpoint_url": self.endpoint_url, "status": self.status, "consecutive_failures": self.consecutive_failures, "last_success_at": self.last_success_at, "last_failure_at": self.last_failure_at, "avg_response_ms": self.avg_response_ms, "created_at": self.created_at}

class TenantWebhookHealth:
    """Manages tenant webhook health."""
    def __init__(self) -> None:
        self._store: Dict[str, WebhookHealthStatus] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", endpoint_url: str = "", status: str = "", consecutive_failures: int = 0, last_success_at: str = "", last_failure_at: str = "", avg_response_ms: float = 0.0) -> WebhookHealthStatus:
        item = WebhookHealthStatus(tenant_id=tenant_id, endpoint_url=endpoint_url, status=status, consecutive_failures=consecutive_failures, last_success_at=last_success_at, last_failure_at=last_failure_at, avg_response_ms=avg_response_ms)
        self._store[item.health_id] = item
        return item
    def get(self, health_id: str) -> Optional[WebhookHealthStatus]:
        return self._store.get(health_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[WebhookHealthStatus]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
