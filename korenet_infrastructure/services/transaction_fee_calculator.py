"""
Transaction Fee Calculator - Round 12 Feature 7.
Configurable fee schedules per rail, amount tier, and tenant.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class FeeType(Enum):
    FLAT = "FLAT"
    PERCENTAGE = "PERCENTAGE"
    TIERED = "TIERED"
    HYBRID = "HYBRID"

@dataclass
class FeeTier:
    min_amount: float = 0.0
    max_amount: float = float("inf")
    flat_fee_zar: float = 0.0
    percentage: float = 0.0

@dataclass
class FeeSchedule:
    schedule_id: str = field(default_factory=lambda: f"FEE-{uuid.uuid4().hex[:10]}")
    name: str = ""
    rail: str = ""
    fee_type: FeeType = FeeType.FLAT
    flat_fee_zar: float = 0.0
    percentage: float = 0.0
    min_fee_zar: float = 0.0
    max_fee_zar: float = 0.0
    tiers: List[FeeTier] = field(default_factory=list)
    tenant_id: str = ""
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"schedule_id": self.schedule_id, "name": self.name, "rail": self.rail, "fee_type": self.fee_type.value, "flat_fee_zar": self.flat_fee_zar, "percentage": self.percentage, "min_fee_zar": self.min_fee_zar, "max_fee_zar": self.max_fee_zar, "tenant_id": self.tenant_id, "enabled": self.enabled, "created_at": self.created_at}

@dataclass
class FeeCalculation:
    calculation_id: str = field(default_factory=lambda: f"FCA-{uuid.uuid4().hex[:10]}")
    schedule_id: str = ""
    amount_zar: float = 0.0
    fee_zar: float = 0.0
    net_amount_zar: float = 0.0
    rail: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"calculation_id": self.calculation_id, "schedule_id": self.schedule_id, "amount_zar": round(self.amount_zar, 2), "fee_zar": round(self.fee_zar, 2), "net_amount_zar": round(self.net_amount_zar, 2), "rail": self.rail, "created_at": self.created_at}

class TransactionFeeCalculator:
    """Configurable fee schedules per rail, amount tier, and tenant."""
    def __init__(self) -> None:
        self._schedules: Dict[str, FeeSchedule] = {}
        self._calculations: List[FeeCalculation] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_schedule(self, name: str, rail: str, fee_type: str = "FLAT", flat_fee_zar: float = 0.0, percentage: float = 0.0, min_fee_zar: float = 0.0, max_fee_zar: float = 0.0, tenant_id: str = "") -> FeeSchedule:
        schedule = FeeSchedule(name=name, rail=rail, fee_type=FeeType(fee_type), flat_fee_zar=flat_fee_zar, percentage=percentage, min_fee_zar=min_fee_zar, max_fee_zar=max_fee_zar, tenant_id=tenant_id)
        self._schedules[schedule.schedule_id] = schedule
        return schedule

    def calculate_fee(self, amount_zar: float, rail: str, tenant_id: str = "") -> FeeCalculation:
        matching = [s for s in self._schedules.values() if s.enabled and s.rail == rail and (not s.tenant_id or s.tenant_id == tenant_id)]
        if not matching:
            calc = FeeCalculation(amount_zar=amount_zar, fee_zar=0.0, net_amount_zar=amount_zar, rail=rail)
            self._calculations.append(calc)
            return calc
        schedule = matching[0]
        fee = 0.0
        if schedule.fee_type == FeeType.FLAT:
            fee = schedule.flat_fee_zar
        elif schedule.fee_type == FeeType.PERCENTAGE:
            fee = amount_zar * schedule.percentage / 100
        elif schedule.fee_type == FeeType.HYBRID:
            fee = schedule.flat_fee_zar + (amount_zar * schedule.percentage / 100)
        if schedule.min_fee_zar and fee < schedule.min_fee_zar: fee = schedule.min_fee_zar
        if schedule.max_fee_zar and fee > schedule.max_fee_zar: fee = schedule.max_fee_zar
        fee = round(fee, 2)
        calc = FeeCalculation(schedule_id=schedule.schedule_id, amount_zar=amount_zar, fee_zar=fee, net_amount_zar=round(amount_zar - fee, 2), rail=rail)
        self._calculations.append(calc)
        return calc

    def list_schedules(self, rail: Optional[str] = None) -> List[FeeSchedule]:
        schedules = list(self._schedules.values())
        if rail: schedules = [s for s in schedules if s.rail == rail]
        return schedules

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_schedules": len(self._schedules), "total_calculations": len(self._calculations), "total_fees_collected_zar": round(sum(c.fee_zar for c in self._calculations), 2), "initialized_at": self._initialized_at}
