"""
Payment Mandate Manager - Round 15 Feature 4.
Debit order mandates with authorization and lifecycle management.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class MandateStatus(Enum):
    PENDING = "PENDING"
    AUTHORIZED = "AUTHORIZED"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"

class MandateFrequency(Enum):
    ONCE = "ONCE"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"

@dataclass
class Mandate:
    mandate_id: str = field(default_factory=lambda: f"MND-{uuid.uuid4().hex[:10]}")
    debtor_name: str = ""
    debtor_account: str = ""
    debtor_bic: str = ""
    creditor_name: str = ""
    creditor_account: str = ""
    creditor_bic: str = ""
    amount_zar: float = 0.0
    frequency: MandateFrequency = MandateFrequency.MONTHLY
    status: MandateStatus = MandateStatus.PENDING
    max_amount_zar: float = 0.0
    start_date: str = ""
    end_date: str = ""
    reference: str = ""
    tenant_id: str = ""
    execution_count: int = 0
    total_collected_zar: float = 0.0
    authorized_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"mandate_id": self.mandate_id, "debtor_name": self.debtor_name, "creditor_name": self.creditor_name, "amount_zar": round(self.amount_zar, 2), "frequency": self.frequency.value, "status": self.status.value, "max_amount_zar": round(self.max_amount_zar, 2), "execution_count": self.execution_count, "total_collected_zar": round(self.total_collected_zar, 2), "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentMandateManager:
    """Debit order mandate management."""
    def __init__(self) -> None:
        self._mandates: Dict[str, Mandate] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_mandate(self, debtor_name: str, debtor_account: str, debtor_bic: str, creditor_name: str, creditor_account: str, creditor_bic: str, amount_zar: float, frequency: str = "MONTHLY", max_amount_zar: float = 0.0, tenant_id: str = "", reference: str = "") -> Mandate:
        mandate = Mandate(debtor_name=debtor_name, debtor_account=debtor_account, debtor_bic=debtor_bic, creditor_name=creditor_name, creditor_account=creditor_account, creditor_bic=creditor_bic, amount_zar=amount_zar, frequency=MandateFrequency(frequency), max_amount_zar=max_amount_zar or amount_zar * 12, tenant_id=tenant_id, reference=reference)
        self._mandates[mandate.mandate_id] = mandate
        return mandate

    def authorize_mandate(self, mandate_id: str) -> Mandate:
        if mandate_id not in self._mandates: raise ValueError(f"Mandate {mandate_id} not found")
        m = self._mandates[mandate_id]
        m.status = MandateStatus.AUTHORIZED
        m.authorized_at = datetime.now(timezone.utc).isoformat()
        return m

    def activate_mandate(self, mandate_id: str) -> Mandate:
        if mandate_id not in self._mandates: raise ValueError(f"Mandate {mandate_id} not found")
        m = self._mandates[mandate_id]
        if m.status != MandateStatus.AUTHORIZED: raise ValueError("Mandate must be authorized first")
        m.status = MandateStatus.ACTIVE
        return m

    def execute_mandate(self, mandate_id: str) -> Mandate:
        if mandate_id not in self._mandates: raise ValueError(f"Mandate {mandate_id} not found")
        m = self._mandates[mandate_id]
        if m.status != MandateStatus.ACTIVE: raise ValueError(f"Mandate is {m.status.value}")
        m.execution_count += 1
        m.total_collected_zar += m.amount_zar
        return m

    def suspend_mandate(self, mandate_id: str) -> Mandate:
        if mandate_id not in self._mandates: raise ValueError(f"Mandate {mandate_id} not found")
        self._mandates[mandate_id].status = MandateStatus.SUSPENDED
        return self._mandates[mandate_id]

    def cancel_mandate(self, mandate_id: str) -> Mandate:
        if mandate_id not in self._mandates: raise ValueError(f"Mandate {mandate_id} not found")
        self._mandates[mandate_id].status = MandateStatus.CANCELLED
        return self._mandates[mandate_id]

    def get_mandate(self, mandate_id: str) -> Optional[Mandate]:
        return self._mandates.get(mandate_id)

    def list_mandates(self, tenant_id: Optional[str] = None, status: Optional[str] = None) -> List[Mandate]:
        mandates = list(self._mandates.values())
        if tenant_id: mandates = [m for m in mandates if m.tenant_id == tenant_id]
        if status:
            try:
                s = MandateStatus(status)
                mandates = [m for m in mandates if m.status == s]
            except ValueError: pass
        return sorted(mandates, key=lambda m: m.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_m = list(self._mandates.values())
        return {"total_mandates": len(all_m), "active": sum(1 for m in all_m if m.status == MandateStatus.ACTIVE), "pending": sum(1 for m in all_m if m.status == MandateStatus.PENDING), "total_collected_zar": round(sum(m.total_collected_zar for m in all_m), 2), "total_executions": sum(m.execution_count for m in all_m), "initialized_at": self._initialized_at}
