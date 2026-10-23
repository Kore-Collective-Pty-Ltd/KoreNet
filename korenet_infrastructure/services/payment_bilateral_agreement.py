"""Payment Bilateral Agreement - Round 33 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class BilateralAgreement:
    agreement_id: str = field(default_factory=lambda: f"PBA-{uuid.uuid4().hex[:10]}")
    party_a: str = ""
    party_b: str = ""
    agreement_type: str = "NETTING"
    effective_date: str = ""
    expiry_date: str = ""
    status: str = "ACTIVE"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"agreement_id": self.agreement_id, "party_a": self.party_a, "party_b": self.party_b, "agreement_type": self.agreement_type, "effective_date": self.effective_date, "expiry_date": self.expiry_date, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBilateralAgreement:
    """Manages payment bilateral agreement."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-bilateral-agreement", BilateralAgreement)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, party_a: str = "", party_b: str = "", agreement_type: str = "", effective_date: str = "", expiry_date: str = "", status: str = "", tenant_id: str = "") -> BilateralAgreement:
        item = BilateralAgreement(party_a=party_a, party_b=party_b, agreement_type=agreement_type, effective_date=effective_date, expiry_date=expiry_date, status=status, tenant_id=tenant_id)
        self._store[item.agreement_id] = item
        return item
    def get(self, agreement_id: str) -> Optional[BilateralAgreement]:
        return self._store.get(agreement_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[BilateralAgreement]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
