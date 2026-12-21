"""Payment Reference Generator - Round 22 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentReference:
    ref_id: str = field(default_factory=lambda: f"PRG-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    reference: str = ""
    reference_type: str = "UNIQUE"
    checksum: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"ref_id": self.ref_id, "kore_id": self.kore_id, "reference": self.reference, "reference_type": self.reference_type, "checksum": self.checksum, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentReferenceGenerator:
    """Manages payment reference generator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-reference-generator", PaymentReference)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", reference: str = "", reference_type: str = "", checksum: str = "", tenant_id: str = "") -> PaymentReference:
        item = PaymentReference(kore_id=kore_id, reference=reference, reference_type=reference_type, checksum=checksum, tenant_id=tenant_id)
        self._store[item.ref_id] = item
        return item
    def get(self, ref_id: str) -> Optional[PaymentReference]:
        return self._store.get(ref_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentReference]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
