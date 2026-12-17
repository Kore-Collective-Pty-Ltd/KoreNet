"""
API Quota Manager - Round 12 Feature 4.
Per-tenant API quota enforcement with configurable limits.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class QuotaPeriod(Enum):
    MINUTE = "MINUTE"
    HOUR = "HOUR"
    DAY = "DAY"
    MONTH = "MONTH"

class QuotaAction(Enum):
    ALLOW = "ALLOW"
    THROTTLE = "THROTTLE"
    BLOCK = "BLOCK"

@dataclass
class QuotaRule:
    rule_id: str = field(default_factory=lambda: f"QRL-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    endpoint_pattern: str = "*"
    max_requests: int = 1000
    period: QuotaPeriod = QuotaPeriod.HOUR
    burst_limit: int = 100
    overage_action: QuotaAction = QuotaAction.THROTTLE
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "tenant_id": self.tenant_id, "endpoint_pattern": self.endpoint_pattern, "max_requests": self.max_requests, "period": self.period.value, "burst_limit": self.burst_limit, "overage_action": self.overage_action.value, "enabled": self.enabled, "created_at": self.created_at}

@dataclass
class QuotaUsage:
    tenant_id: str = ""
    endpoint: str = ""
    period_key: str = ""
    request_count: int = 0
    last_request_at: str = ""

@dataclass
class QuotaCheckResult:
    allowed: bool = True
    action: QuotaAction = QuotaAction.ALLOW
    remaining: int = 0
    limit: int = 0
    used: int = 0
    retry_after_seconds: int = 0
    def to_dict(self) -> Dict[str, Any]:
        return {"allowed": self.allowed, "action": self.action.value, "remaining": self.remaining, "limit": self.limit, "used": self.used, "retry_after_seconds": self.retry_after_seconds}

class APIQuotaManager:
    """Per-tenant API quota enforcement."""
    def __init__(self) -> None:
        self._rules: Dict[str, QuotaRule] = {}
        self._usage: Dict[str, QuotaUsage] = {}
        self._checks: int = 0
        self._blocks: int = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_rule(self, tenant_id: str, max_requests: int = 1000, period: str = "HOUR", endpoint_pattern: str = "*", burst_limit: int = 100, overage_action: str = "THROTTLE") -> QuotaRule:
        rule = QuotaRule(tenant_id=tenant_id, max_requests=max_requests, period=QuotaPeriod(period), endpoint_pattern=endpoint_pattern, burst_limit=burst_limit, overage_action=QuotaAction(overage_action))
        self._rules[rule.rule_id] = rule
        return rule

    def _get_period_key(self, period: QuotaPeriod) -> str:
        now = datetime.now(timezone.utc)
        if period == QuotaPeriod.MINUTE: return now.strftime("%Y%m%d%H%M")
        elif period == QuotaPeriod.HOUR: return now.strftime("%Y%m%d%H")
        elif period == QuotaPeriod.DAY: return now.strftime("%Y%m%d")
        return now.strftime("%Y%m")

    def check_quota(self, tenant_id: str, endpoint: str = "/") -> QuotaCheckResult:
        self._checks += 1
        matching_rules = [r for r in self._rules.values() if r.tenant_id == tenant_id and r.enabled and (r.endpoint_pattern == "*" or r.endpoint_pattern in endpoint)]
        if not matching_rules:
            return QuotaCheckResult(allowed=True, action=QuotaAction.ALLOW)
        rule = matching_rules[0]
        period_key = self._get_period_key(rule.period)
        usage_key = f"{tenant_id}:{endpoint}:{period_key}"
        usage = self._usage.get(usage_key, QuotaUsage(tenant_id=tenant_id, endpoint=endpoint, period_key=period_key))
        usage.request_count += 1
        usage.last_request_at = datetime.now(timezone.utc).isoformat()
        self._usage[usage_key] = usage
        remaining = max(0, rule.max_requests - usage.request_count)
        if usage.request_count > rule.max_requests:
            self._blocks += 1
            return QuotaCheckResult(allowed=rule.overage_action != QuotaAction.BLOCK, action=rule.overage_action, remaining=0, limit=rule.max_requests, used=usage.request_count, retry_after_seconds=60)
        return QuotaCheckResult(allowed=True, action=QuotaAction.ALLOW, remaining=remaining, limit=rule.max_requests, used=usage.request_count)

    def get_usage(self, tenant_id: str) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for key, usage in self._usage.items():
            if usage.tenant_id == tenant_id:
                result[key] = usage.request_count
        return result

    def list_rules(self, tenant_id: Optional[str] = None) -> List[QuotaRule]:
        rules = list(self._rules.values())
        if tenant_id: rules = [r for r in rules if r.tenant_id == tenant_id]
        return rules

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_rules": len(self._rules), "total_checks": self._checks, "total_blocks": self._blocks, "block_rate": round(self._blocks / max(self._checks, 1) * 100, 2), "active_periods": len(self._usage), "initialized_at": self._initialized_at}
