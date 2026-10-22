"""Payment Confirmation Tracker - Round 34 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ConfirmationTracker:
    tracker_id: str = field(default_factory=lambda: f"PCT-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    confirmation_type: str = "BANK"
    confirmed: bool = False
    confirmed_at: str = ""
    source: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"tracker_id": self.tracker_id, "kore_id": self.kore_id, "confirmation_type": self.confirmation_type, "confirmed": self.confirmed, "confirmed_at": self.confirmed_at, "source": self.source, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentConfirmationTracker:
    """Manages payment confirmation tracker."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-confirmation-tracker", ConfirmationTracker)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", confirmation_type: str = "", confirmed: bool = False, confirmed_at: str = "", source: str = "", tenant_id: str = "") -> ConfirmationTracker:
        item = ConfirmationTracker(kore_id=kore_id, confirmation_type=confirmation_type, confirmed=confirmed, confirmed_at=confirmed_at, source=source, tenant_id=tenant_id)
        self._store[item.tracker_id] = item
        return item
    def get(self, tracker_id: str) -> Optional[ConfirmationTracker]:
        return self._store.get(tracker_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ConfirmationTracker]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
