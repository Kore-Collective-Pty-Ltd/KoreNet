"""Payment Sanctions Monitor - Round 28 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SanctionsAlert:
    alert_id: str = field(default_factory=lambda: f"SAM-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    entity_name: str = ""
    list_source: str = ""
    match_score: float = 0.0
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"alert_id": self.alert_id, "kore_id": self.kore_id, "entity_name": self.entity_name, "list_source": self.list_source, "match_score": self.match_score, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentSanctionsMonitor:
    """Manages payment sanctions monitor."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-sanctions-monitor", SanctionsAlert)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", entity_name: str = "", list_source: str = "", match_score: float = 0.0, status: str = "", tenant_id: str = "") -> SanctionsAlert:
        item = SanctionsAlert(kore_id=kore_id, entity_name=entity_name, list_source=list_source, match_score=match_score, status=status, tenant_id=tenant_id)
        self._store[item.alert_id] = item
        return item
    def get(self, alert_id: str) -> Optional[SanctionsAlert]:
        return self._store.get(alert_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SanctionsAlert]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
