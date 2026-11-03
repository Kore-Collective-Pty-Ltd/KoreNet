"""Enhancement #15 — Liquidity Forecasting Engine.

Short- and mid-term liquidity projection built from three inputs:

  * the current intraday liquidity position (opening balances, per currency),
  * scheduled cash-flow events (settlement schedules, payroll runs, expected
    inflows/outflows), each carrying a confidence weight,
  * a horizon in days.

Produces a per-day projected-balance ladder per currency, plus the minimum
projected balance and the set of days where projected liquidity breaches a
configurable buffer. Fully deterministic — every method takes an explicit
``today`` so forecasts are reproducible and unit-testable.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from .liquidity import IntradayLiquidityPositionService
from .money import Money, currency_exponent


class CashFlowDirection(str, Enum):
    INFLOW = "INFLOW"
    OUTFLOW = "OUTFLOW"


def _today() -> date:
    return datetime.now(timezone.utc).date()


@dataclass
class CashFlowEvent:
    value_date: date
    currency: str
    direction: CashFlowDirection
    amount_minor: int
    source: str = ""
    confidence: float = 1.0        # 0..1 probability the flow occurs as scheduled
    description: str = ""
    domain: str = ""
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def signed_expected_minor(self) -> int:
        conf = max(0.0, min(1.0, self.confidence))
        magnitude = int(round(self.amount_minor * conf))
        return magnitude if self.direction is CashFlowDirection.INFLOW else -magnitude

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "value_date": self.value_date.isoformat(),
            "currency": self.currency.upper(),
            "direction": self.direction.value,
            "amount_minor": self.amount_minor,
            "confidence": self.confidence,
            "source": self.source,
            "domain": self.domain,
            "description": self.description,
        }


@dataclass
class ForecastPoint:
    day: str
    opening_minor: int
    inflow_minor: int
    outflow_minor: int
    closing_minor: int

    def to_dict(self) -> dict:
        return {
            "day": self.day,
            "opening_minor": self.opening_minor,
            "inflow_minor": self.inflow_minor,
            "outflow_minor": self.outflow_minor,
            "closing_minor": self.closing_minor,
        }


@dataclass
class ForecastResult:
    currency: str
    horizon_days: int
    buffer_minor: int
    points: List[ForecastPoint]
    min_projected_minor: int
    shortfall_days: List[str]

    def to_dict(self) -> dict:
        return {
            "currency": self.currency,
            "horizon_days": self.horizon_days,
            "buffer_minor": self.buffer_minor,
            "min_projected_minor": self.min_projected_minor,
            "shortfall_days": self.shortfall_days,
            "points": [p.to_dict() for p in self.points],
        }


class LiquidityForecastEngine:
    def __init__(self, liquidity: IntradayLiquidityPositionService) -> None:
        self._liquidity = liquidity
        self._lock = threading.RLock()
        self._events: List[CashFlowEvent] = []

    # ── schedule ────────────────────────────────────────────────────────
    def schedule(self, event: CashFlowEvent) -> CashFlowEvent:
        with self._lock:
            self._events.append(event)
        return event

    def schedule_many(self, events: List[CashFlowEvent]) -> None:
        with self._lock:
            self._events.extend(events)

    def clear_schedule(self) -> None:
        with self._lock:
            self._events.clear()

    def events(self, currency: Optional[str] = None) -> List[CashFlowEvent]:
        with self._lock:
            evs = list(self._events)
        if currency:
            evs = [e for e in evs if e.currency.upper() == currency.upper()]
        return evs

    # ── forecast ────────────────────────────────────────────────────────
    def _opening_by_currency(self) -> Dict[str, int]:
        opening: Dict[str, int] = {}
        for pos in self._liquidity.by_currency():
            opening[pos.currency] = pos.balance_minor
        return opening

    def forecast(
        self,
        *,
        currency: str,
        horizon_days: int = 14,
        today: Optional[date] = None,
        buffer: Optional[Money] = None,
        events: Optional[List[CashFlowEvent]] = None,
    ) -> ForecastResult:
        currency = currency.upper()
        today = today or _today()
        buffer_minor = buffer.minor if buffer is not None else 0
        opening = self._opening_by_currency().get(currency, 0)

        evs = events if events is not None else self.events(currency)
        by_day: Dict[date, List[CashFlowEvent]] = {}
        for e in evs:
            if e.currency.upper() != currency:
                continue
            by_day.setdefault(e.value_date, []).append(e)

        points: List[ForecastPoint] = []
        running = opening
        min_projected = opening
        shortfall_days: List[str] = []
        for offset in range(horizon_days + 1):
            day = today + timedelta(days=offset)
            day_events = by_day.get(day, [])
            inflow = sum(e.signed_expected_minor() for e in day_events if e.direction is CashFlowDirection.INFLOW)
            outflow = sum(-e.signed_expected_minor() for e in day_events if e.direction is CashFlowDirection.OUTFLOW)
            opening_day = running
            running = opening_day + inflow - outflow
            points.append(ForecastPoint(day.isoformat(), opening_day, inflow, outflow, running))
            min_projected = min(min_projected, running)
            if running < buffer_minor:
                shortfall_days.append(day.isoformat())

        return ForecastResult(
            currency=currency, horizon_days=horizon_days, buffer_minor=buffer_minor,
            points=points, min_projected_minor=min_projected, shortfall_days=shortfall_days,
        )
