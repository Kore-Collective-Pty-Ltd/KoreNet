"""Payment Limit Manager - Round 18 Feature 2."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class LimitPeriod(Enum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    PER_TRANSACTION = "PER_TRANSACTION"

@dataclass
class PaymentLimit:
    limit_id: str = field(default_factory=lambda: f"LMT-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    account_id: str = ""
    rail: str = ""
    period: LimitPeriod = LimitPeriod.DAILY
    max_amount: float = 0.0
    max_count: int = 0
    current_amount: float = 0.0
    current_count: int = 0
    enabled: bool = True
    period_start: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"limit_id": self.limit_id, "tenant_id": self.tenant_id, "account_id": self.account_id, "rail": self.rail, "period": self.period.value, "max_amount": self.max_amount, "max_count": self.max_count, "current_amount": self.current_amount, "current_count": self.current_count, "enabled": self.enabled, "created_at": self.created_at}

class PaymentLimitManager:
    def __init__(self) -> None:
        self._limits: Dict[str, PaymentLimit] = {}
        self._violations: List[Dict[str, Any]] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create_limit(self, tenant_id: str, period: str = "DAILY", max_amount: float = 0.0, max_count: int = 0, account_id: str = "", rail: str = "") -> PaymentLimit:
        lim = PaymentLimit(tenant_id=tenant_id, account_id=account_id, rail=rail, period=LimitPeriod(period), max_amount=max_amount, max_count=max_count)
        self._limits[lim.limit_id] = lim
        return lim
    def check_limit(self, tenant_id: str, amount: float, rail: str = "") -> Dict[str, Any]:
        applicable = [l for l in self._limits.values() if l.enabled and l.tenant_id == tenant_id and (not l.rail or l.rail == rail)]
        violations = []
        for lim in applicable:
            if lim.max_amount > 0 and lim.current_amount + amount > lim.max_amount:
                violations.append({"limit_id": lim.limit_id, "type": "amount", "current": lim.current_amount, "requested": amount, "max": lim.max_amount})
            if lim.max_count > 0 and lim.current_count + 1 > lim.max_count:
                violations.append({"limit_id": lim.limit_id, "type": "count", "current": lim.current_count, "max": lim.max_count})
        result = {"allowed": len(violations) == 0, "violations": violations, "checked_at": datetime.now(timezone.utc).isoformat()}
        if violations: self._violations.append(result)
        return result
    def record_usage(self, tenant_id: str, amount: float, rail: str = "") -> None:
        for lim in self._limits.values():
            if lim.enabled and lim.tenant_id == tenant_id and (not lim.rail or lim.rail == rail):
                lim.current_amount += amount
                lim.current_count += 1
    def reset_period(self, limit_id: str) -> PaymentLimit:
        if limit_id not in self._limits: raise ValueError(f"Limit {limit_id} not found")
        lim = self._limits[limit_id]
        lim.current_amount = 0.0
        lim.current_count = 0
        lim.period_start = datetime.now(timezone.utc).isoformat()
        return lim
    def create(self, tenant_id: str = "", period: str = "DAILY", max_amount: float = 0.0, max_count: int = 0, account_id: str = "", rail: str = "") -> PaymentLimit:
        return self.create_limit(tenant_id=tenant_id, period=period, max_amount=max_amount, max_count=max_count, account_id=account_id, rail=rail)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentLimit]:
        items = list(self._limits.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        ls = list(self._limits.values())
        return {"total_limits": len(ls), "enabled": sum(1 for l in ls if l.enabled), "total_violations": len(self._violations), "initialized_at": self._initialized_at}
