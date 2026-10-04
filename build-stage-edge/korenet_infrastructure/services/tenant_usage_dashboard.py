"""
Tenant Usage Dashboard - Round 16 Feature 5.
Real-time usage analytics per tenant with quota tracking.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class UsageMetric:
    metric_name: str = ""
    current_value: float = 0.0
    limit_value: float = 0.0
    unit: str = ""
    usage_pct: float = 0.0

@dataclass
class TenantUsage:
    tenant_id: str = ""
    metrics: Dict[str, UsageMetric] = field(default_factory=dict)
    total_api_calls: int = 0
    total_payments: int = 0
    total_amount_zar: float = 0.0
    period: str = ""
    last_updated_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"tenant_id": self.tenant_id, "total_api_calls": self.total_api_calls, "total_payments": self.total_payments, "total_amount_zar": round(self.total_amount_zar, 2), "metrics": {k: {"current": v.current_value, "limit": v.limit_value, "usage_pct": round(v.usage_pct, 1)} for k, v in self.metrics.items()}, "period": self.period, "last_updated_at": self.last_updated_at}

class TenantUsageDashboard:
    """Real-time usage analytics per tenant."""
    def __init__(self) -> None:
        self._usage: Dict[str, TenantUsage] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _ensure_tenant(self, tenant_id: str) -> TenantUsage:
        if tenant_id not in self._usage:
            self._usage[tenant_id] = TenantUsage(tenant_id=tenant_id)
        return self._usage[tenant_id]

    def record_api_call(self, tenant_id: str) -> TenantUsage:
        usage = self._ensure_tenant(tenant_id)
        usage.total_api_calls += 1
        usage.last_updated_at = datetime.now(timezone.utc).isoformat()
        return usage

    def record_payment(self, tenant_id: str, amount_zar: float) -> TenantUsage:
        usage = self._ensure_tenant(tenant_id)
        usage.total_payments += 1
        usage.total_amount_zar += amount_zar
        usage.last_updated_at = datetime.now(timezone.utc).isoformat()
        return usage

    def set_quota(self, tenant_id: str, metric_name: str, limit_value: float, unit: str = "") -> UsageMetric:
        usage = self._ensure_tenant(tenant_id)
        metric = usage.metrics.get(metric_name, UsageMetric(metric_name=metric_name))
        metric.limit_value = limit_value
        metric.unit = unit
        usage.metrics[metric_name] = metric
        return metric

    def update_metric(self, tenant_id: str, metric_name: str, value: float) -> UsageMetric:
        usage = self._ensure_tenant(tenant_id)
        metric = usage.metrics.get(metric_name, UsageMetric(metric_name=metric_name))
        metric.current_value = value
        if metric.limit_value > 0:
            metric.usage_pct = (value / metric.limit_value) * 100
        usage.metrics[metric_name] = metric
        usage.last_updated_at = datetime.now(timezone.utc).isoformat()
        return metric

    def get_usage(self, tenant_id: str) -> Optional[TenantUsage]:
        return self._usage.get(tenant_id)

    def list_usage(self) -> List[TenantUsage]:
        return list(self._usage.values())

    def get_dashboard(self) -> Dict[str, Any]:
        all_u = list(self._usage.values())
        return {"total_tenants": len(all_u), "total_api_calls": sum(u.total_api_calls for u in all_u), "total_payments": sum(u.total_payments for u in all_u), "total_amount_zar": round(sum(u.total_amount_zar for u in all_u), 2), "initialized_at": self._initialized_at}
