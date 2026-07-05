"""
Tenant SLA Tracker - Round 14 Feature 6.
Per-tenant SLA monitoring with breach detection.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class SLATier(Enum):
    BRONZE = "BRONZE"
    SILVER = "SILVER"
    GOLD = "GOLD"
    PLATINUM = "PLATINUM"

class SLAStatus(Enum):
    COMPLIANT = "COMPLIANT"
    WARNING = "WARNING"
    BREACHED = "BREACHED"

@dataclass
class TenantSLA:
    sla_id: str = field(default_factory=lambda: f"SLA-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    tier: SLATier = SLATier.SILVER
    uptime_target_pct: float = 99.9
    latency_target_ms: float = 500.0
    current_uptime_pct: float = 100.0
    current_avg_latency_ms: float = 0.0
    status: SLAStatus = SLAStatus.COMPLIANT
    breach_count: int = 0
    samples: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"sla_id": self.sla_id, "tenant_id": self.tenant_id, "tier": self.tier.value, "uptime_target_pct": self.uptime_target_pct, "latency_target_ms": self.latency_target_ms, "current_uptime_pct": round(self.current_uptime_pct, 3), "current_avg_latency_ms": round(self.current_avg_latency_ms, 2), "status": self.status.value, "breach_count": self.breach_count, "created_at": self.created_at}

TIER_TARGETS = {SLATier.BRONZE: (99.0, 1000), SLATier.SILVER: (99.5, 500), SLATier.GOLD: (99.9, 200), SLATier.PLATINUM: (99.99, 100)}

class TenantSLATracker:
    """Per-tenant SLA monitoring with breach detection."""
    def __init__(self) -> None:
        self._slas: Dict[str, TenantSLA] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_sla(self, tenant_id: str, tier: str = "SILVER") -> TenantSLA:
        t = SLATier(tier)
        targets = TIER_TARGETS[t]
        sla = TenantSLA(tenant_id=tenant_id, tier=t, uptime_target_pct=targets[0], latency_target_ms=float(targets[1]))
        self._slas[sla.sla_id] = sla
        return sla

    def record_sample(self, sla_id: str, is_up: bool = True, latency_ms: float = 0.0) -> TenantSLA:
        if sla_id not in self._slas: raise ValueError(f"SLA {sla_id} not found")
        sla = self._slas[sla_id]
        sla.samples += 1
        total_up = sla.current_uptime_pct * (sla.samples - 1) / 100
        if is_up: total_up += 1
        sla.current_uptime_pct = (total_up / sla.samples) * 100
        sla.current_avg_latency_ms = ((sla.current_avg_latency_ms * (sla.samples - 1)) + latency_ms) / sla.samples
        if sla.current_uptime_pct < sla.uptime_target_pct or sla.current_avg_latency_ms > sla.latency_target_ms:
            if sla.current_uptime_pct < sla.uptime_target_pct - 1:
                sla.status = SLAStatus.BREACHED
                sla.breach_count += 1
            else:
                sla.status = SLAStatus.WARNING
        else:
            sla.status = SLAStatus.COMPLIANT
        return sla

    def get_sla(self, sla_id: str) -> Optional[TenantSLA]:
        return self._slas.get(sla_id)

    def get_sla_by_tenant(self, tenant_id: str) -> Optional[TenantSLA]:
        return next((s for s in self._slas.values() if s.tenant_id == tenant_id), None)

    def list_slas(self, status: Optional[str] = None) -> List[TenantSLA]:
        slas = list(self._slas.values())
        if status:
            try:
                s = SLAStatus(status)
                slas = [sl for sl in slas if sl.status == s]
            except ValueError: pass
        return slas

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._slas.values())
        return {"total_slas": len(all_s), "compliant": sum(1 for s in all_s if s.status == SLAStatus.COMPLIANT), "warning": sum(1 for s in all_s if s.status == SLAStatus.WARNING), "breached": sum(1 for s in all_s if s.status == SLAStatus.BREACHED), "total_breaches": sum(s.breach_count for s in all_s), "initialized_at": self._initialized_at}
