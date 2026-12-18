"""Payment Mandate Validator - Round 27 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class MandateValidation:
    validation_id: str = field(default_factory=lambda: f"MNV-{uuid.uuid4().hex[:10]}")
    mandate_ref: str = ""
    mandate_type: str = "DEBIT_ORDER"
    debtor_account: str = ""
    creditor_account: str = ""
    valid: bool = False
    reason: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"validation_id": self.validation_id, "mandate_ref": self.mandate_ref, "mandate_type": self.mandate_type, "debtor_account": self.debtor_account, "creditor_account": self.creditor_account, "valid": self.valid, "reason": self.reason, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentMandateValidator:
    """Manages payment mandate validator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-mandate-validator", MandateValidation)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, mandate_ref: str = "", mandate_type: str = "", debtor_account: str = "", creditor_account: str = "", valid: bool = False, reason: str = "", tenant_id: str = "") -> MandateValidation:
        item = MandateValidation(mandate_ref=mandate_ref, mandate_type=mandate_type, debtor_account=debtor_account, creditor_account=creditor_account, valid=valid, reason=reason, tenant_id=tenant_id)
        self._store[item.validation_id] = item
        return item
    def get(self, validation_id: str) -> Optional[MandateValidation]:
        return self._store.get(validation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[MandateValidation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
