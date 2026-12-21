"""Payment Regulatory Hold - Round 31 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class RegulatoryHold:
    hold_id: str = field(default_factory=lambda: f"PRH-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    hold_reason: str = ""
    authority: str = ""
    amount_zar: float = 0.0
    status: str = "HELD"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"hold_id": self.hold_id, "kore_id": self.kore_id, "hold_reason": self.hold_reason, "authority": self.authority, "amount_zar": self.amount_zar, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentRegulatoryHold:
    """Manages payment regulatory hold."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-regulatory-hold", RegulatoryHold)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", hold_reason: str = "", authority: str = "", amount_zar: float = 0.0, status: str = "", tenant_id: str = "") -> RegulatoryHold:
        item = RegulatoryHold(kore_id=kore_id, hold_reason=hold_reason, authority=authority, amount_zar=amount_zar, status=status, tenant_id=tenant_id)
        self._store[item.hold_id] = item
        return item
    def get(self, hold_id: str) -> Optional[RegulatoryHold]:
        return self._store.get(hold_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[RegulatoryHold]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
