"""Payment Instruction Builder - Round 21 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentInstruction:
    instruction_id: str = field(default_factory=lambda: f"PIB-{uuid.uuid4().hex[:10]}")
    format_type: str = "pacs.008"
    debtor_name: str = ""
    debtor_account: str = ""
    debtor_bic: str = ""
    creditor_name: str = ""
    creditor_account: str = ""
    creditor_bic: str = ""
    amount_zar: float = 0.0
    currency: str = "ZAR"
    reference: str = ""
    status: str = "DRAFT"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"instruction_id": self.instruction_id, "format_type": self.format_type, "debtor_name": self.debtor_name, "debtor_account": self.debtor_account, "debtor_bic": self.debtor_bic, "creditor_name": self.creditor_name, "creditor_account": self.creditor_account, "creditor_bic": self.creditor_bic, "amount_zar": self.amount_zar, "currency": self.currency, "reference": self.reference, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentInstructionBuilder:
    """Manages payment instruction builder."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-instruction-builder", PaymentInstruction)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, format_type: str = "", debtor_name: str = "", debtor_account: str = "", debtor_bic: str = "", creditor_name: str = "", creditor_account: str = "", creditor_bic: str = "", amount_zar: float = 0.0, currency: str = "", reference: str = "", status: str = "", tenant_id: str = "") -> PaymentInstruction:
        item = PaymentInstruction(format_type=format_type, debtor_name=debtor_name, debtor_account=debtor_account, debtor_bic=debtor_bic, creditor_name=creditor_name, creditor_account=creditor_account, creditor_bic=creditor_bic, amount_zar=amount_zar, currency=currency, reference=reference, status=status, tenant_id=tenant_id)
        self._store[item.instruction_id] = item
        return item
    def get(self, instruction_id: str) -> Optional[PaymentInstruction]:
        return self._store.get(instruction_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentInstruction]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
