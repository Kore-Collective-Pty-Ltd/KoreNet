"""Payment Escrow V2 - Round 18 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class EscrowV2:
    escrow_id: str = field(default_factory=lambda: f"ESC-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    payer_id: str = ""
    beneficiary_id: str = ""
    total_amount_zar: float = 0.0
    funded_amount_zar: float = 0.0
    released_amount_zar: float = 0.0
    status: str = "CREATED"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"escrow_id": self.escrow_id, "kore_id": self.kore_id, "payer_id": self.payer_id, "beneficiary_id": self.beneficiary_id, "total_amount_zar": self.total_amount_zar, "funded_amount_zar": self.funded_amount_zar, "released_amount_zar": self.released_amount_zar, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentEscrowV2:
    """Manages payment escrow v2."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-escrow-v2", EscrowV2)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", payer_id: str = "", beneficiary_id: str = "", total_amount_zar: float = 0.0, funded_amount_zar: float = 0.0, released_amount_zar: float = 0.0, status: str = "", tenant_id: str = "") -> EscrowV2:
        item = EscrowV2(kore_id=kore_id, payer_id=payer_id, beneficiary_id=beneficiary_id, total_amount_zar=total_amount_zar, funded_amount_zar=funded_amount_zar, released_amount_zar=released_amount_zar, status=status, tenant_id=tenant_id)
        self._store[item.escrow_id] = item
        return item
    def get(self, escrow_id: str) -> Optional[EscrowV2]:
        return self._store.get(escrow_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[EscrowV2]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
