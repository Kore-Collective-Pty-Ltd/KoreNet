"""Payment Netting Calculator - Round 26 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class NettingResult:
    netting_id: str = field(default_factory=lambda: f"PNC-{uuid.uuid4().hex[:10]}")
    party_a: str = ""
    party_b: str = ""
    gross_a_to_b_zar: float = 0.0
    gross_b_to_a_zar: float = 0.0
    net_amount_zar: float = 0.0
    net_direction: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"netting_id": self.netting_id, "party_a": self.party_a, "party_b": self.party_b, "gross_a_to_b_zar": self.gross_a_to_b_zar, "gross_b_to_a_zar": self.gross_b_to_a_zar, "net_amount_zar": self.net_amount_zar, "net_direction": self.net_direction, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentNettingCalculator:
    """Manages payment netting calculator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-netting-calculator", NettingResult)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, party_a: str = "", party_b: str = "", gross_a_to_b_zar: float = 0.0, gross_b_to_a_zar: float = 0.0, net_amount_zar: float = 0.0, net_direction: str = "", tenant_id: str = "") -> NettingResult:
        item = NettingResult(party_a=party_a, party_b=party_b, gross_a_to_b_zar=gross_a_to_b_zar, gross_b_to_a_zar=gross_b_to_a_zar, net_amount_zar=net_amount_zar, net_direction=net_direction, tenant_id=tenant_id)
        self._store[item.netting_id] = item
        return item
    def get(self, netting_id: str) -> Optional[NettingResult]:
        return self._store.get(netting_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[NettingResult]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
