"""Enhancement #16 — Liquidity Stress & Scenario Engine.

Applies deterministic stress transformations to the scheduled cash-flow set and
re-runs the forecast (#15), then reports the change in minimum projected
liquidity and any buffer breaches the scenario introduces. Supported scenarios:

  * SETTLEMENT_SPIKE      outflows scaled up over a window
  * DELAYED_INFLOWS       inflows shifted later by N days
  * RAIL_OUTAGE           inflows on a named rail/source pushed past an outage
  * BATCH_TIMING          outflows pulled earlier by N days (concentration)
  * PAYROLL_CONCENTRATION a large payroll outflow injected on one day

Scenarios never mutate the live schedule — they operate on a copy, so running a
stress test has no side effects on the real forecast.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import List, Optional

from .forecasting import (
    CashFlowDirection,
    CashFlowEvent,
    ForecastResult,
    LiquidityForecastEngine,
)
from .money import Money


class ScenarioType(str, Enum):
    SETTLEMENT_SPIKE = "SETTLEMENT_SPIKE"
    DELAYED_INFLOWS = "DELAYED_INFLOWS"
    RAIL_OUTAGE = "RAIL_OUTAGE"
    BATCH_TIMING = "BATCH_TIMING"
    PAYROLL_CONCENTRATION = "PAYROLL_CONCENTRATION"


@dataclass
class StressScenario:
    scenario: ScenarioType
    # generic knobs (used per scenario type)
    factor: float = 1.0                 # spike multiplier
    shift_days: int = 0                 # delay/pull-forward magnitude
    window_start: Optional[date] = None
    window_end: Optional[date] = None
    source_match: str = ""              # rail/source substring for RAIL_OUTAGE
    inject_amount_minor: int = 0        # payroll concentration amount
    inject_date: Optional[date] = None
    inject_currency: str = ""

    def to_dict(self) -> dict:
        return {
            "scenario": self.scenario.value,
            "factor": self.factor,
            "shift_days": self.shift_days,
            "window_start": self.window_start.isoformat() if self.window_start else None,
            "window_end": self.window_end.isoformat() if self.window_end else None,
            "source_match": self.source_match,
            "inject_amount_minor": self.inject_amount_minor,
            "inject_date": self.inject_date.isoformat() if self.inject_date else None,
            "inject_currency": self.inject_currency,
        }


@dataclass
class StressResult:
    scenario: dict
    currency: str
    base_min_minor: int
    stressed_min_minor: int
    base_shortfall_days: List[str]
    stressed_shortfall_days: List[str]
    stressed_forecast: dict

    @property
    def delta_minor(self) -> int:
        return self.stressed_min_minor - self.base_min_minor

    @property
    def introduces_breach(self) -> bool:
        return len(self.stressed_shortfall_days) > len(self.base_shortfall_days)

    def to_dict(self) -> dict:
        return {
            "scenario": self.scenario,
            "currency": self.currency,
            "base_min_minor": self.base_min_minor,
            "stressed_min_minor": self.stressed_min_minor,
            "delta_minor": self.delta_minor,
            "introduces_breach": self.introduces_breach,
            "base_shortfall_days": self.base_shortfall_days,
            "stressed_shortfall_days": self.stressed_shortfall_days,
            "stressed_forecast": self.stressed_forecast,
        }


class StressTestEngine:
    def __init__(self, forecaster: LiquidityForecastEngine) -> None:
        self._forecaster = forecaster

    def _in_window(self, scenario: StressScenario, d: date) -> bool:
        if scenario.window_start and d < scenario.window_start:
            return False
        if scenario.window_end and d > scenario.window_end:
            return False
        return True

    def _apply(self, scenario: StressScenario, events: List[CashFlowEvent], currency: str) -> List[CashFlowEvent]:
        out: List[CashFlowEvent] = [copy.copy(e) for e in events if e.currency.upper() == currency.upper()]
        t = scenario.scenario
        if t is ScenarioType.SETTLEMENT_SPIKE:
            for e in out:
                if e.direction is CashFlowDirection.OUTFLOW and self._in_window(scenario, e.value_date):
                    e.amount_minor = int(round(e.amount_minor * max(0.0, scenario.factor)))
        elif t is ScenarioType.DELAYED_INFLOWS:
            for e in out:
                if e.direction is CashFlowDirection.INFLOW and self._in_window(scenario, e.value_date):
                    e.value_date = e.value_date + timedelta(days=scenario.shift_days)
        elif t is ScenarioType.RAIL_OUTAGE:
            for e in out:
                if (e.direction is CashFlowDirection.INFLOW
                        and scenario.source_match
                        and scenario.source_match.lower() in (e.source or "").lower()):
                    e.value_date = e.value_date + timedelta(days=max(1, scenario.shift_days))
        elif t is ScenarioType.BATCH_TIMING:
            for e in out:
                if e.direction is CashFlowDirection.OUTFLOW and self._in_window(scenario, e.value_date):
                    e.value_date = e.value_date - timedelta(days=scenario.shift_days)
        elif t is ScenarioType.PAYROLL_CONCENTRATION:
            if scenario.inject_amount_minor > 0 and scenario.inject_date is not None:
                out.append(CashFlowEvent(
                    value_date=scenario.inject_date,
                    currency=scenario.inject_currency or currency,
                    direction=CashFlowDirection.OUTFLOW,
                    amount_minor=scenario.inject_amount_minor,
                    source="stress:payroll_concentration",
                    description="injected payroll concentration",
                ))
        return out

    def run(
        self,
        scenario: StressScenario,
        *,
        currency: str,
        horizon_days: int = 14,
        today: Optional[date] = None,
        buffer: Optional[Money] = None,
    ) -> StressResult:
        base_events = self._forecaster.events(currency)
        base = self._forecaster.forecast(
            currency=currency, horizon_days=horizon_days, today=today,
            buffer=buffer, events=base_events,
        )
        stressed_events = self._apply(scenario, base_events, currency)
        stressed = self._forecaster.forecast(
            currency=currency, horizon_days=horizon_days, today=today,
            buffer=buffer, events=stressed_events,
        )
        return StressResult(
            scenario=scenario.to_dict(), currency=currency.upper(),
            base_min_minor=base.min_projected_minor,
            stressed_min_minor=stressed.min_projected_minor,
            base_shortfall_days=base.shortfall_days,
            stressed_shortfall_days=stressed.shortfall_days,
            stressed_forecast=stressed.to_dict(),
        )

    def run_suite(
        self, scenarios: List[StressScenario], *, currency: str,
        horizon_days: int = 14, today: Optional[date] = None, buffer: Optional[Money] = None,
    ) -> List[dict]:
        return [
            self.run(s, currency=currency, horizon_days=horizon_days, today=today, buffer=buffer).to_dict()
            for s in scenarios
        ]
