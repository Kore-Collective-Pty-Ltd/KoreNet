"""Corridor Analytics — Trade corridor performance metrics and optimization.

Tracks per-corridor:
- Volume/velocity
- Fee revenue
- Counterparty activity
- Seasonal patterns
- Capacity utilization
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class CorridorTrade:
    corridor_id: str
    direction: str
    amount_usd: Decimal
    asset: str
    counterparty: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class CorridorMetrics:
    corridor_id: str
    volume_24h_usd: Decimal = Decimal("0")
    volume_7d_usd: Decimal = Decimal("0")
    trade_count_24h: int = 0
    avg_trade_size_usd: Decimal = Decimal("0")
    fee_revenue_usd: Decimal = Decimal("0")
    top_counterparties: list[str] = field(default_factory=list)
    utilization_pct: Decimal = Decimal("0")
    capacity_usd: Decimal = Decimal("0")


class CorridorAnalytics:
    """Tracks and analyzes trade corridor performance."""

    def __init__(self) -> None:
        self._trades: list[CorridorTrade] = []
        self._corridor_capacity: dict[str, Decimal] = {
            "africa-gulf": Decimal("12_500_000"),
            "gulf-asia": Decimal("12_500_000"),
            "asia-europe": Decimal("10_000_000"),
        }

    def record_trade(self, trade: CorridorTrade) -> None:
        self._trades.append(trade)

    def get_metrics(self, corridor_id: str) -> CorridorMetrics:
        now = time.time()
        day_ago = now - 86400
        week_ago = now - 604800

        corridor_trades = [t for t in self._trades if t.corridor_id == corridor_id]
        trades_24h = [t for t in corridor_trades if t.timestamp > day_ago]
        trades_7d = [t for t in corridor_trades if t.timestamp > week_ago]

        volume_24h = sum(t.amount_usd for t in trades_24h)
        volume_7d = sum(t.amount_usd for t in trades_7d)
        avg_size = volume_24h / len(trades_24h) if trades_24h else Decimal("0")

        # Top counterparties
        cp_volume: dict[str, Decimal] = defaultdict(Decimal)
        for t in trades_24h:
            cp_volume[t.counterparty] += t.amount_usd
        top_cps = sorted(cp_volume.keys(), key=lambda k: cp_volume[k], reverse=True)[:5]

        capacity = self._corridor_capacity.get(corridor_id, Decimal("10_000_000"))
        utilization = (volume_24h / capacity * 100) if capacity > 0 else Decimal("0")

        return CorridorMetrics(
            corridor_id=corridor_id,
            volume_24h_usd=volume_24h,
            volume_7d_usd=volume_7d,
            trade_count_24h=len(trades_24h),
            avg_trade_size_usd=avg_size,
            fee_revenue_usd=volume_24h * Decimal("0.001"),  # 10bps
            top_counterparties=top_cps,
            utilization_pct=utilization,
            capacity_usd=capacity,
        )

    def get_all_metrics(self) -> dict:
        return {
            cid: {
                "volume_24h_usd": str(m.volume_24h_usd),
                "volume_7d_usd": str(m.volume_7d_usd),
                "trade_count_24h": m.trade_count_24h,
                "avg_trade_size_usd": str(m.avg_trade_size_usd),
                "fee_revenue_usd": str(m.fee_revenue_usd),
                "utilization_pct": str(m.utilization_pct),
                "capacity_usd": str(m.capacity_usd),
            }
            for cid in self._corridor_capacity
            for m in [self.get_metrics(cid)]
        }
