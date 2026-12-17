"""Payment Corridor Rate Limiter - Round 20 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CorridorRateLimit:
    limit_id: str = field(default_factory=lambda: f"CRL-{uuid.uuid4().hex[:10]}")
    corridor: str = ""
    max_per_minute: int = 100
    current_count: int = 0
    window_start: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    enabled: bool = True
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"limit_id": self.limit_id, "corridor": self.corridor, "max_per_minute": self.max_per_minute, "current_count": self.current_count, "window_start": self.window_start, "enabled": self.enabled, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentCorridorRateLimiter:
    """Manages payment corridor rate limiter."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-corridor-rate-limiter", CorridorRateLimit)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, corridor: str = "", max_per_minute: int = 0, current_count: int = 0, window_start: str = "", enabled: bool = True, tenant_id: str = "") -> CorridorRateLimit:
        item = CorridorRateLimit(corridor=corridor, max_per_minute=max_per_minute, current_count=current_count, window_start=window_start, enabled=enabled, tenant_id=tenant_id)
        self._store[item.limit_id] = item
        return item
    def get(self, limit_id: str) -> Optional[CorridorRateLimit]:
        return self._store.get(limit_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CorridorRateLimit]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
