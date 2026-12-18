"""
Dynamic Pricing Engine - Round 13 Feature 2.
Real-time fee adjustment based on volume, time, demand.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class PricingStrategy(Enum):
    FIXED = "FIXED"
    VOLUME_BASED = "VOLUME_BASED"
    TIME_BASED = "TIME_BASED"
    DEMAND_BASED = "DEMAND_BASED"

@dataclass
class PricingRule:
    rule_id: str = field(default_factory=lambda: f"DPR-{uuid.uuid4().hex[:10]}")
    name: str = ""
    strategy: PricingStrategy = PricingStrategy.FIXED
    base_fee_zar: float = 0.0
    base_percentage: float = 0.0
    volume_discount_pct: float = 0.0
    volume_threshold: int = 100
    peak_multiplier: float = 1.5
    off_peak_multiplier: float = 0.8
    rail: str = ""
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "name": self.name, "strategy": self.strategy.value, "base_fee_zar": self.base_fee_zar, "base_percentage": self.base_percentage, "rail": self.rail, "enabled": self.enabled, "created_at": self.created_at}

@dataclass
class PricingResult:
    result_id: str = field(default_factory=lambda: f"DPX-{uuid.uuid4().hex[:10]}")
    rule_id: str = ""
    original_fee_zar: float = 0.0
    adjusted_fee_zar: float = 0.0
    discount_applied: float = 0.0
    multiplier: float = 1.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"result_id": self.result_id, "rule_id": self.rule_id, "original_fee_zar": round(self.original_fee_zar, 2), "adjusted_fee_zar": round(self.adjusted_fee_zar, 2), "discount_applied": round(self.discount_applied, 2), "multiplier": self.multiplier, "created_at": self.created_at}

class DynamicPricingEngine:
    """Real-time fee adjustment."""
    def __init__(self) -> None:
        self._rules: Dict[str, PricingRule] = {}
        self._results: List[PricingResult] = []
        self._volume_counters: Dict[str, int] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_rule(self, name: str, strategy: str = "FIXED", base_fee_zar: float = 0.0, base_percentage: float = 0.0, rail: str = "", volume_discount_pct: float = 0.0, volume_threshold: int = 100, peak_multiplier: float = 1.5) -> PricingRule:
        rule = PricingRule(name=name, strategy=PricingStrategy(strategy), base_fee_zar=base_fee_zar, base_percentage=base_percentage, rail=rail, volume_discount_pct=volume_discount_pct, volume_threshold=volume_threshold, peak_multiplier=peak_multiplier)
        self._rules[rule.rule_id] = rule
        return rule

    def calculate_price(self, amount_zar: float, rail: str, tenant_id: str = "", is_peak: bool = False) -> PricingResult:
        matching = [r for r in self._rules.values() if r.enabled and (not r.rail or r.rail == rail)]
        if not matching:
            result = PricingResult(original_fee_zar=0, adjusted_fee_zar=0)
            self._results.append(result)
            return result
        rule = matching[0]
        base_fee = rule.base_fee_zar + (amount_zar * rule.base_percentage / 100)
        multiplier = 1.0
        discount = 0.0
        vol_key = f"{tenant_id}:{rail}"
        self._volume_counters[vol_key] = self._volume_counters.get(vol_key, 0) + 1
        if rule.strategy == PricingStrategy.VOLUME_BASED and self._volume_counters[vol_key] > rule.volume_threshold:
            discount = base_fee * rule.volume_discount_pct / 100
        if rule.strategy == PricingStrategy.TIME_BASED or rule.strategy == PricingStrategy.DEMAND_BASED:
            multiplier = rule.peak_multiplier if is_peak else rule.off_peak_multiplier
        adjusted = round((base_fee - discount) * multiplier, 2)
        result = PricingResult(rule_id=rule.rule_id, original_fee_zar=base_fee, adjusted_fee_zar=adjusted, discount_applied=discount, multiplier=multiplier)
        self._results.append(result)
        return result

    def list_rules(self) -> List[PricingRule]:
        return list(self._rules.values())

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_rules": len(self._rules), "total_calculations": len(self._results), "total_fees_zar": round(sum(r.adjusted_fee_zar for r in self._results), 2), "total_discounts_zar": round(sum(r.discount_applied for r in self._results), 2), "initialized_at": self._initialized_at}
