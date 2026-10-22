"""Payment Beneficiary Directory - Round 25 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class BeneficiaryEntry:
    entry_id: str = field(default_factory=lambda: f"PBD-{uuid.uuid4().hex[:10]}")
    name: str = ""
    account_number: str = ""
    bic: str = ""
    bank_name: str = ""
    verified: bool = False
    verification_date: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "name": self.name, "account_number": self.account_number, "bic": self.bic, "bank_name": self.bank_name, "verified": self.verified, "verification_date": self.verification_date, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBeneficiaryDirectory:
    """Manages payment beneficiary directory."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-beneficiary-directory", BeneficiaryEntry)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", account_number: str = "", bic: str = "", bank_name: str = "", verified: bool = False, verification_date: str = "", tenant_id: str = "") -> BeneficiaryEntry:
        item = BeneficiaryEntry(name=name, account_number=account_number, bic=bic, bank_name=bank_name, verified=verified, verification_date=verification_date, tenant_id=tenant_id)
        self._store[item.entry_id] = item
        return item
    def get(self, entry_id: str) -> Optional[BeneficiaryEntry]:
        return self._store.get(entry_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[BeneficiaryEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
