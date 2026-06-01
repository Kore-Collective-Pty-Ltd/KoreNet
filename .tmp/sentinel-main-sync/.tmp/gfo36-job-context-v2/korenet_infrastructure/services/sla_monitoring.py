"""
SLA Monitoring & Enforcement — Round 9 Feature 5.

Service Level Agreement tracking, breach detection, penalty calculation,
uptime monitoring, and SLA reporting with configurable thresholds.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class SLAStatus(Enum):
    COMPLIANT = "COMPLIANT"
    WARNING = "WARNING"
    BREACHED = "BREACHED"
    SUSPENDED = "SUSPENDED"


class SLAMetricType(Enum):
    UPTIME = "UPTIME"
    LATENCY = "LATENCY"
    THROUGHPUT = "THROUGHPUT"
    ERROR_RATE = "ERROR_RATE"
    SETTLEMENT_TIME = "SETTLEMENT_TIME"
    RESPONSE_TIME = "RESPONSE_TIME"


class SLATier(Enum):
    BRONZE = "BRONZE"
    SILVER = "SILVER"
    GOLD = "GOLD"
    PLATINUM = "PLATINUM"


SLA_THRESHOLDS = {
    SLATier.BRONZE: {"uptime_pct": 99.0, "max_latency_ms": 5000, "max_error_rate": 5.0},
    SLATier.SILVER: {"uptime_pct": 99.5, "max_latency_ms": 2000, "max_error_rate": 2.0},
    SLATier.GOLD: {"uptime_pct": 99.9, "max_latency_ms": 500, "max_error_rate": 0.5},
    SLATier.PLATINUM: {"uptime_pct": 99.99, "max_latency_ms": 100, "max_error_rate": 0.1},
}


@dataclass
class SLAContract:
    contract_id: str
    service_name: str
    tier: SLATier
    status: SLAStatus = SLAStatus.COMPLIANT
    uptime_pct: float = 100.0
    avg_latency_ms: float = 0.0
    error_rate_pct: float = 0.0
    total_checks: int = 0
    breaches: int = 0
    penalties_zar: float = 0.0
    created_at: str = ""
    last_checked_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "service_name": self.service_name,
            "tier": self.tier.value,
            "status": self.status.value,
            "uptime_pct": self.uptime_pct,
            "avg_latency_ms": self.avg_latency_ms,
            "error_rate_pct": self.error_rate_pct,
            "total_checks": self.total_checks,
            "breaches": self.breaches,
            "penalties_zar": self.penalties_zar,
            "created_at": self.created_at,
            "last_checked_at": self.last_checked_at,
        }


@dataclass
class SLABreach:
    breach_id: str
    contract_id: str
    metric_type: SLAMetricType
    threshold_value: float
    actual_value: float
    penalty_zar: float = 0.0
    acknowledged: bool = False
    detected_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "breach_id": self.breach_id,
            "contract_id": self.contract_id,
            "metric_type": self.metric_type.value,
            "threshold_value": self.threshold_value,
            "actual_value": self.actual_value,
            "penalty_zar": self.penalty_zar,
            "acknowledged": self.acknowledged,
            "detected_at": self.detected_at,
        }


@dataclass
class UptimeRecord:
    record_id: str
    service_name: str
    is_up: bool
    latency_ms: float = 0.0
    status_code: int = 200
    checked_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "service_name": self.service_name,
            "is_up": self.is_up,
            "latency_ms": self.latency_ms,
            "status_code": self.status_code,
            "checked_at": self.checked_at,
        }


class SLAMonitoringManager:
    """Monitors SLA compliance, detects breaches, calculates penalties."""

    def __init__(self) -> None:
        self._contracts: Dict[str, SLAContract] = {}
        self._breaches: List[SLABreach] = []
        self._uptime_records: List[UptimeRecord] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_contract(
        self,
        service_name: str,
        tier: str = "SILVER",
    ) -> SLAContract:
        cid = f"SLA-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        contract = SLAContract(
            contract_id=cid,
            service_name=service_name,
            tier=SLATier(tier),
            created_at=now,
            last_checked_at=now,
        )
        self._contracts[cid] = contract
        return contract

    def record_check(
        self,
        service_name: str,
        is_up: bool = True,
        latency_ms: float = 0.0,
        status_code: int = 200,
    ) -> UptimeRecord:
        rid = f"UPT-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        record = UptimeRecord(
            record_id=rid,
            service_name=service_name,
            is_up=is_up,
            latency_ms=latency_ms,
            status_code=status_code,
            checked_at=now,
        )
        self._uptime_records.append(record)
        return record

    def evaluate_contract(self, contract_id: str) -> SLAContract:
        if contract_id not in self._contracts:
            raise ValueError(f"Contract {contract_id} not found")
        contract = self._contracts[contract_id]
        now = datetime.now(timezone.utc).isoformat()

        records = [r for r in self._uptime_records if r.service_name == contract.service_name]
        if not records:
            contract.last_checked_at = now
            contract.total_checks += 1
            return contract

        up_count = sum(1 for r in records if r.is_up)
        contract.uptime_pct = round(up_count / len(records) * 100, 4)
        contract.avg_latency_ms = round(sum(r.latency_ms for r in records) / len(records), 2)
        error_count = sum(1 for r in records if r.status_code >= 500)
        contract.error_rate_pct = round(error_count / len(records) * 100, 2)
        contract.total_checks += 1
        contract.last_checked_at = now

        thresholds = SLA_THRESHOLDS[contract.tier]
        breached = False

        if contract.uptime_pct < thresholds["uptime_pct"]:
            breached = True
            penalty = round((thresholds["uptime_pct"] - contract.uptime_pct) * 100, 2)
            breach = SLABreach(
                breach_id=f"BRE-{uuid.uuid4().hex[:10]}",
                contract_id=contract_id,
                metric_type=SLAMetricType.UPTIME,
                threshold_value=thresholds["uptime_pct"],
                actual_value=contract.uptime_pct,
                penalty_zar=penalty,
                detected_at=now,
            )
            self._breaches.append(breach)
            contract.penalties_zar += penalty
            contract.breaches += 1

        if contract.avg_latency_ms > thresholds["max_latency_ms"]:
            breached = True
            penalty = round((contract.avg_latency_ms - thresholds["max_latency_ms"]) * 0.1, 2)
            breach = SLABreach(
                breach_id=f"BRE-{uuid.uuid4().hex[:10]}",
                contract_id=contract_id,
                metric_type=SLAMetricType.LATENCY,
                threshold_value=float(thresholds["max_latency_ms"]),
                actual_value=contract.avg_latency_ms,
                penalty_zar=penalty,
                detected_at=now,
            )
            self._breaches.append(breach)
            contract.penalties_zar += penalty
            contract.breaches += 1

        if breached:
            contract.status = SLAStatus.BREACHED
        elif contract.uptime_pct < thresholds["uptime_pct"] + 0.5:
            contract.status = SLAStatus.WARNING
        else:
            contract.status = SLAStatus.COMPLIANT

        return contract

    def acknowledge_breach(self, breach_id: str) -> SLABreach:
        for breach in self._breaches:
            if breach.breach_id == breach_id:
                breach.acknowledged = True
                return breach
        raise ValueError(f"Breach {breach_id} not found")

    def get_contract(self, contract_id: str) -> SLAContract:
        if contract_id not in self._contracts:
            raise ValueError(f"Contract {contract_id} not found")
        return self._contracts[contract_id]

    def list_contracts(self, status: Optional[str] = None) -> List[SLAContract]:
        contracts = list(self._contracts.values())
        if status:
            contracts = [c for c in contracts if c.status.value == status]
        return contracts

    def list_breaches(self, contract_id: Optional[str] = None) -> List[SLABreach]:
        breaches = self._breaches
        if contract_id:
            breaches = [b for b in breaches if b.contract_id == contract_id]
        return breaches

    def list_uptime_records(self, service_name: Optional[str] = None, limit: int = 100) -> List[UptimeRecord]:
        records = self._uptime_records
        if service_name:
            records = [r for r in records if r.service_name == service_name]
        return records[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "total_contracts": len(self._contracts),
            "compliant": sum(1 for c in self._contracts.values() if c.status == SLAStatus.COMPLIANT),
            "warning": sum(1 for c in self._contracts.values() if c.status == SLAStatus.WARNING),
            "breached": sum(1 for c in self._contracts.values() if c.status == SLAStatus.BREACHED),
            "total_breaches": len(self._breaches),
            "unacknowledged_breaches": sum(1 for b in self._breaches if not b.acknowledged),
            "total_penalties_zar": round(sum(c.penalties_zar for c in self._contracts.values()), 2),
            "total_uptime_checks": len(self._uptime_records),
            "initialized_at": self._initialized_at,
        }
