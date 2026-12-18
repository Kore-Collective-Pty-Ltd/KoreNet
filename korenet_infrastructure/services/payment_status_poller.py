"""Payment Status Poller - Round 21 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PollConfig:
    poll_id: str = field(default_factory=lambda: f"PSP-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    external_ref: str = ""
    poll_url: str = ""
    interval_seconds: int = 30
    max_attempts: int = 100
    current_attempts: int = 0
    last_status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"poll_id": self.poll_id, "kore_id": self.kore_id, "external_ref": self.external_ref, "poll_url": self.poll_url, "interval_seconds": self.interval_seconds, "max_attempts": self.max_attempts, "current_attempts": self.current_attempts, "last_status": self.last_status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentStatusPoller:
    """Manages payment status poller."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-status-poller", PollConfig)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", external_ref: str = "", poll_url: str = "", interval_seconds: int = 0, max_attempts: int = 0, current_attempts: int = 0, last_status: str = "", tenant_id: str = "") -> PollConfig:
        item = PollConfig(kore_id=kore_id, external_ref=external_ref, poll_url=poll_url, interval_seconds=interval_seconds, max_attempts=max_attempts, current_attempts=current_attempts, last_status=last_status, tenant_id=tenant_id)
        self._store[item.poll_id] = item
        return item
    def get(self, poll_id: str) -> Optional[PollConfig]:
        return self._store.get(poll_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PollConfig]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
