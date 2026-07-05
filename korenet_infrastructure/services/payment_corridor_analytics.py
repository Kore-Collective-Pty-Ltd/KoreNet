"""
Payment Corridor Analytics - Round 13 Feature 1.
Per-corridor volume, latency, success rate tracking with trends.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CorridorMetric:
    corridor: str = ""
    total_volume: int = 0
    total_amount_zar: float = 0.0
    success_count: int = 0
    failure_count: int = 0
    avg_latency_ms: float = 0.0
    latency_samples: List[float] = field(default_factory=list)
    def success_rate(self) -> float:
        total = self.success_count + self.failure_count
        return round(self.success_count / max(total, 1) * 100, 2)
    def to_dict(self) -> Dict[str, Any]:
        return {"corridor": self.corridor, "total_volume": self.total_volume, "total_amount_zar": round(self.total_amount_zar, 2), "success_rate": self.success_rate(), "avg_latency_ms": round(self.avg_latency_ms, 2), "success_count": self.success_count, "failure_count": self.failure_count}

class PaymentCorridorAnalytics:
    """Per-corridor analytics engine."""
    def __init__(self) -> None:
        self._corridors: Dict[str, CorridorMetric] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def record_payment(self, sender_country: str, receiver_country: str, amount_zar: float, latency_ms: float = 0.0, success: bool = True) -> CorridorMetric:
        corridor = f"{sender_country}->{receiver_country}"
        if corridor not in self._corridors:
            self._corridors[corridor] = CorridorMetric(corridor=corridor)
        m = self._corridors[corridor]
        m.total_volume += 1
        m.total_amount_zar += amount_zar
        if success: m.success_count += 1
        else: m.failure_count += 1
        m.latency_samples.append(latency_ms)
        m.avg_latency_ms = sum(m.latency_samples) / len(m.latency_samples)
        return m

    def get_corridor(self, sender_country: str, receiver_country: str) -> Optional[CorridorMetric]:
        return self._corridors.get(f"{sender_country}->{receiver_country}")

    def list_corridors(self) -> List[CorridorMetric]:
        return sorted(self._corridors.values(), key=lambda c: c.total_volume, reverse=True)

    def get_top_corridors(self, limit: int = 10) -> List[CorridorMetric]:
        return self.list_corridors()[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        all_c = list(self._corridors.values())
        return {"total_corridors": len(all_c), "total_volume": sum(c.total_volume for c in all_c), "total_amount_zar": round(sum(c.total_amount_zar for c in all_c), 2), "avg_success_rate": round(sum(c.success_rate() for c in all_c) / max(len(all_c), 1), 2), "top_corridors": [c.to_dict() for c in self.get_top_corridors(5)], "initialized_at": self._initialized_at}
