"""Payment Receipt Generator - Round 18 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentReceipt:
    receipt_id: str = field(default_factory=lambda: f"RCP-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    payer_name: str = ""
    payer_account: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    amount_zar: float = 0.0
    rail: str = "EFT"
    reference: str = ""
    status: str = "GENERATED"
    format_type: str = "JSON"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"receipt_id": self.receipt_id, "kore_id": self.kore_id, "payer_name": self.payer_name, "payer_account": self.payer_account, "beneficiary_name": self.beneficiary_name, "beneficiary_account": self.beneficiary_account, "amount_zar": self.amount_zar, "rail": self.rail, "reference": self.reference, "status": self.status, "format_type": self.format_type, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentReceiptGenerator:
    """Manages payment receipt generator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-receipt-generator", PaymentReceipt)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", payer_name: str = "", payer_account: str = "", beneficiary_name: str = "", beneficiary_account: str = "", amount_zar: float = 0.0, rail: str = "", reference: str = "", status: str = "", format_type: str = "", tenant_id: str = "") -> PaymentReceipt:
        item = PaymentReceipt(kore_id=kore_id, payer_name=payer_name, payer_account=payer_account, beneficiary_name=beneficiary_name, beneficiary_account=beneficiary_account, amount_zar=amount_zar, rail=rail, reference=reference, status=status, format_type=format_type, tenant_id=tenant_id)
        self._store[item.receipt_id] = item
        return item
    def get(self, receipt_id: str) -> Optional[PaymentReceipt]:
        return self._store.get(receipt_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentReceipt]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
