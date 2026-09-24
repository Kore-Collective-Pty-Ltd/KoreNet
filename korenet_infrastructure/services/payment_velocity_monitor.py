"""
Payment Velocity Monitor - Round 14 Feature 1.
Real-time velocity checks per account/tenant with auto-blocking.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class VelocityAction(Enum):
    ALLOW = "ALLOW"
    WARN = "WARN"
    BLOCK = "BLOCK"
    REVIEW = "REVIEW"

@dataclass
class VelocityRule:
    rule_id: str = field(default_factory=lambda: f"VEL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    max_count: int = 100
    max_amount_zar: float = 1000000.0
    window_minutes: int = 60
    action: VelocityAction = VelocityAction.BLOCK
    tenant_id: str = ""
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "name": self.name, "max_count": self.max_count, "max_amount_zar": self.max_amount_zar, "window_minutes": self.window_minutes, "action": self.action.value, "tenant_id": self.tenant_id, "enabled": self.enabled, "created_at": self.created_at}

@dataclass
class VelocityEvent:
    account_id: str = ""
    amount_zar: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class VelocityCheckResult:
    allowed: bool = True
    action: VelocityAction = VelocityAction.ALLOW
    current_count: int = 0
    current_amount_zar: float = 0.0
    rule_id: str = ""
    reason: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"allowed": self.allowed, "action": self.action.value, "current_count": self.current_count, "current_amount_zar": round(self.current_amount_zar, 2), "rule_id": self.rule_id, "reason": self.reason}

class PaymentVelocityMonitor:
    """Real-time velocity checks with auto-blocking."""
    def __init__(self) -> None:
        self._rules: Dict[str, VelocityRule] = {}
        self._events: Dict[str, List[VelocityEvent]] = {}
        self._checks = 0
        self._blocks = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_rule(self, name: str, max_count: int = 100, max_amount_zar: float = 1000000.0, window_minutes: int = 60, action: str = "BLOCK", tenant_id: str = "") -> VelocityRule:
        rule = VelocityRule(name=name, max_count=max_count, max_amount_zar=max_amount_zar, window_minutes=window_minutes, action=VelocityAction(action), tenant_id=tenant_id)
        self._rules[rule.rule_id] = rule
        return rule

    def check_velocity(self, account_id: str, amount_zar: float, tenant_id: str = "") -> VelocityCheckResult:
        self._checks += 1
        now = datetime.now(timezone.utc)
        if account_id not in self._events:
            self._events[account_id] = []
        self._events[account_id].append(VelocityEvent(account_id=account_id, amount_zar=amount_zar))
        matching_rules = [r for r in self._rules.values() if r.enabled and (not r.tenant_id or r.tenant_id == tenant_id)]
        for rule in matching_rules:
            cutoff = now - timedelta(minutes=rule.window_minutes)
            window_events = [e for e in self._events[account_id] if datetime.fromisoformat(e.timestamp) >= cutoff]
            count = len(window_events)
            total = sum(e.amount_zar for e in window_events)
            if count > rule.max_count:
                self._blocks += 1
                return VelocityCheckResult(allowed=False, action=rule.action, current_count=count, current_amount_zar=total, rule_id=rule.rule_id, reason=f"Count {count} exceeds limit {rule.max_count}")
            if total > rule.max_amount_zar:
                self._blocks += 1
                return VelocityCheckResult(allowed=False, action=rule.action, current_count=count, current_amount_zar=total, rule_id=rule.rule_id, reason=f"Amount R{total:.2f} exceeds limit R{rule.max_amount_zar:.2f}")
        events = self._events.get(account_id, [])
        return VelocityCheckResult(allowed=True, current_count=len(events), current_amount_zar=sum(e.amount_zar for e in events))

    def list_rules(self) -> List[VelocityRule]:
        return list(self._rules.values())

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_rules": len(self._rules), "total_checks": self._checks, "total_blocks": self._blocks, "block_rate": round(self._blocks / max(self._checks, 1) * 100, 2), "tracked_accounts": len(self._events), "initialized_at": self._initialized_at}
