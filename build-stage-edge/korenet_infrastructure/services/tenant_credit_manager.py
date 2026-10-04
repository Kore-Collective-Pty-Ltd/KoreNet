"""
Tenant Credit Manager - Round 17 Feature 7.
Prepaid credit/balance management with top-up and auto-debit.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class CreditTxnType(Enum):
    TOP_UP = "TOP_UP"
    DEBIT = "DEBIT"
    REFUND = "REFUND"
    ADJUSTMENT = "ADJUSTMENT"

@dataclass
class CreditTransaction:
    txn_id: str = field(default_factory=lambda: f"CTR-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    txn_type: CreditTxnType = CreditTxnType.TOP_UP
    amount_zar: float = 0.0
    balance_after: float = 0.0
    description: str = ""
    reference: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"txn_id": self.txn_id, "tenant_id": self.tenant_id, "txn_type": self.txn_type.value, "amount_zar": round(self.amount_zar, 2), "balance_after": round(self.balance_after, 2), "description": self.description, "reference": self.reference, "created_at": self.created_at}

@dataclass
class TenantCredit:
    tenant_id: str = ""
    balance_zar: float = 0.0
    credit_limit_zar: float = 0.0
    low_balance_threshold: float = 100.0
    auto_topup_enabled: bool = False
    auto_topup_amount: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"tenant_id": self.tenant_id, "balance_zar": round(self.balance_zar, 2), "credit_limit_zar": round(self.credit_limit_zar, 2), "low_balance_threshold": self.low_balance_threshold, "auto_topup_enabled": self.auto_topup_enabled, "created_at": self.created_at}

class TenantCreditManager:
    """Prepaid credit/balance management."""
    def __init__(self) -> None:
        self._credits: Dict[str, TenantCredit] = {}
        self._transactions: List[CreditTransaction] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_account(self, tenant_id: str, credit_limit_zar: float = 0.0, low_balance_threshold: float = 100.0) -> TenantCredit:
        if tenant_id in self._credits: raise ValueError(f"Credit account for {tenant_id} already exists")
        credit = TenantCredit(tenant_id=tenant_id, credit_limit_zar=credit_limit_zar, low_balance_threshold=low_balance_threshold)
        self._credits[tenant_id] = credit
        return credit

    def top_up(self, tenant_id: str, amount_zar: float, description: str = "", reference: str = "") -> CreditTransaction:
        if tenant_id not in self._credits: raise ValueError(f"Credit account for {tenant_id} not found")
        if amount_zar <= 0: raise ValueError("Amount must be positive")
        credit = self._credits[tenant_id]
        credit.balance_zar += amount_zar
        txn = CreditTransaction(tenant_id=tenant_id, txn_type=CreditTxnType.TOP_UP, amount_zar=amount_zar, balance_after=credit.balance_zar, description=description, reference=reference)
        self._transactions.append(txn)
        return txn

    def debit(self, tenant_id: str, amount_zar: float, description: str = "", reference: str = "") -> CreditTransaction:
        if tenant_id not in self._credits: raise ValueError(f"Credit account for {tenant_id} not found")
        credit = self._credits[tenant_id]
        available = credit.balance_zar + credit.credit_limit_zar
        if amount_zar > available: raise ValueError(f"Insufficient credit: available R{available:.2f}, requested R{amount_zar:.2f}")
        credit.balance_zar -= amount_zar
        txn = CreditTransaction(tenant_id=tenant_id, txn_type=CreditTxnType.DEBIT, amount_zar=amount_zar, balance_after=credit.balance_zar, description=description, reference=reference)
        self._transactions.append(txn)
        return txn

    def get_balance(self, tenant_id: str) -> float:
        credit = self._credits.get(tenant_id)
        return credit.balance_zar if credit else 0.0

    def set_auto_topup(self, tenant_id: str, enabled: bool, amount_zar: float = 0.0) -> TenantCredit:
        if tenant_id not in self._credits: raise ValueError(f"Credit account for {tenant_id} not found")
        credit = self._credits[tenant_id]
        credit.auto_topup_enabled = enabled
        credit.auto_topup_amount = amount_zar
        return credit

    def get_account(self, tenant_id: str) -> Optional[TenantCredit]:
        return self._credits.get(tenant_id)

    def list_transactions(self, tenant_id: Optional[str] = None, limit: int = 100) -> List[CreditTransaction]:
        txns = self._transactions
        if tenant_id: txns = [t for t in txns if t.tenant_id == tenant_id]
        return txns[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_c = list(self._credits.values())
        return {"total_accounts": len(all_c), "total_balance_zar": round(sum(c.balance_zar for c in all_c), 2), "total_transactions": len(self._transactions), "total_top_ups_zar": round(sum(t.amount_zar for t in self._transactions if t.txn_type == CreditTxnType.TOP_UP), 2), "total_debits_zar": round(sum(t.amount_zar for t in self._transactions if t.txn_type == CreditTxnType.DEBIT), 2), "initialized_at": self._initialized_at}
