"""Payment Statement Generator - Round 29 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentStatement:
    statement_id: str = field(default_factory=lambda: f"PSG-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    period_start: str = ""
    period_end: str = ""
    total_debits_zar: float = 0.0
    total_credits_zar: float = 0.0
    balance_zar: float = 0.0
    status: str = "GENERATED"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"statement_id": self.statement_id, "tenant_id": self.tenant_id, "period_start": self.period_start, "period_end": self.period_end, "total_debits_zar": self.total_debits_zar, "total_credits_zar": self.total_credits_zar, "balance_zar": self.balance_zar, "status": self.status, "created_at": self.created_at}

class PaymentStatementGenerator:
    """Manages payment statement generator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-statement-generator", PaymentStatement)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", period_start: str = "", period_end: str = "", total_debits_zar: float = 0.0, total_credits_zar: float = 0.0, balance_zar: float = 0.0, status: str = "") -> PaymentStatement:
        item = PaymentStatement(tenant_id=tenant_id, period_start=period_start, period_end=period_end, total_debits_zar=total_debits_zar, total_credits_zar=total_credits_zar, balance_zar=balance_zar, status=status)
        self._store[item.statement_id] = item
        return item
    def get(self, statement_id: str) -> Optional[PaymentStatement]:
        return self._store.get(statement_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentStatement]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
