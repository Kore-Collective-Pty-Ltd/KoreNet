"""Metrics & Monitoring — Structured telemetry for Omega777.

Emits structured JSON metrics for:
- NAV movement
- Arbitrage P&L
- Liquidity depth
- Execution latency
- Risk events
- Capital recycling rate
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class MetricPoint:
    name: str
    value: Decimal
    labels: dict[str, str] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class MetricsCollector:
    """Collects and exposes Omega777 operational metrics."""

    def __init__(self) -> None:
        self._metrics: dict[str, list[MetricPoint]] = {}
        self._counters: dict[str, int] = {}
        self._gauges: dict[str, Decimal] = {}

    def increment(self, name: str, value: int = 1, labels: dict[str, str] | None = None) -> None:
        key = f"{name}:{labels}" if labels else name
        self._counters[key] = self._counters.get(key, 0) + value

    def gauge(self, name: str, value: Decimal, labels: dict[str, str] | None = None) -> None:
        key = f"{name}:{labels}" if labels else name
        self._gauges[key] = value

    def record(self, point: MetricPoint) -> None:
        if point.name not in self._metrics:
            self._metrics[point.name] = []
        self._metrics[point.name].append(point)
        # Keep last 1000 points per metric
        if len(self._metrics[point.name]) > 1000:
            self._metrics[point.name] = self._metrics[point.name][-1000:]

    def get_snapshot(self) -> dict:
        return {
            "counters": dict(self._counters),
            "gauges": {k: str(v) for k, v in self._gauges.items()},
            "series_count": {k: len(v) for k, v in self._metrics.items()},
        }


# Predefined metric names
class Omega777Metrics:
    # NAV
    NAV_VALUE = "omega777.nav.value"
    NAV_TOTAL_RESERVES = "omega777.nav.total_reserves"

    # Arbitrage
    ARB_OPPORTUNITIES = "omega777.arb.opportunities"
    ARB_EXECUTIONS = "omega777.arb.executions"
    ARB_PNL = "omega777.arb.pnl"

    # Liquidity
    LIQUIDITY_BID_DEPTH = "omega777.liquidity.bid_depth"
    LIQUIDITY_ASK_DEPTH = "omega777.liquidity.ask_depth"

    # Execution
    EXECUTION_LATENCY_MS = "omega777.execution.latency_ms"
    EXECUTION_ORDERS = "omega777.execution.orders_total"
    EXECUTION_FILLS = "omega777.execution.fills_total"
    EXECUTION_REJECTS = "omega777.execution.rejects_total"

    # Routing
    ROUTE_SPLITS = "omega777.routing.splits"
    ROUTE_SINGLE_VENUE = "omega777.routing.single_venue"

    # Risk
    RISK_HALTS = "omega777.risk.halts"
    RISK_LEVEL = "omega777.risk.level"

    # Capital
    CAPITAL_FEES_EARNED = "omega777.capital.fees_earned"
    CAPITAL_REINVESTED = "omega777.capital.reinvested"

    # Corridors
    CORRIDOR_VOLUME = "omega777.corridors.volume"
    CORRIDOR_TRADES = "omega777.corridors.trades"

    # Blocs
    BLOC_VOLUME = "omega777.blocs.volume"
    BLOC_MEMBERS = "omega777.blocs.members"
