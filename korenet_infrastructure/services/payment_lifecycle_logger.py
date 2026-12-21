"""Payment Lifecycle Logger - Round 24 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class LifecycleEvent:
    event_id: str = field(default_factory=lambda: f"PLL-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    from_state: str = ""
    to_state: str = ""
    trigger: str = ""
    actor: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"event_id": self.event_id, "kore_id": self.kore_id, "from_state": self.from_state, "to_state": self.to_state, "trigger": self.trigger, "actor": self.actor, "metadata": self.metadata, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentLifecycleLogger:
    """Manages payment lifecycle logger."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-lifecycle-logger", LifecycleEvent)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", from_state: str = "", to_state: str = "", trigger: str = "", actor: str = "", metadata: Optional[Dict] = None, tenant_id: str = "") -> LifecycleEvent:
        item = LifecycleEvent(kore_id=kore_id, from_state=from_state, to_state=to_state, trigger=trigger, actor=actor, metadata=metadata or {}, tenant_id=tenant_id)
        self._store[item.event_id] = item
        return item
    def get(self, event_id: str) -> Optional[LifecycleEvent]:
        return self._store.get(event_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[LifecycleEvent]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
