"""Tests for Liquidity Risk — concentration, forecasting, stress
(services/shared/liquidity_risk.py)."""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

from liquidity_risk import (  # noqa: E402
    STANDARD_SCENARIOS,
    CashFlowEvent,
    ConcentrationLimitEngine,
    LimitDimension,
    LiquidityForecaster,
    LiquidityRiskError,
    StressEngine,
    StressScenario,
)


# ------------------------------------------------------------- concentration
def test_limit_negative_rejected():
    eng = ConcentrationLimitEngine()
    with pytest.raises(LiquidityRiskError):
        eng.set_limit("BANK", "FNB", "ZAR", "-1")


def test_dimension_coerce_invalid():
    with pytest.raises(LiquidityRiskError):
        LimitDimension.coerce("PLANET")


def test_concentration_breach_detected():
    eng = ConcentrationLimitEngine()
    eng.set_limit(LimitDimension.BANK, "FNB", "ZAR", "1000")
    breaches = eng.evaluate("BANK", "ZAR", {"FNB": "1500", "ABSA": "200"})
    assert len(breaches) == 1
    assert breaches[0].key == "FNB"
    assert breaches[0].excess == Decimal("500")


def test_concentration_no_limit_no_breach():
    eng = ConcentrationLimitEngine()
    breaches = eng.evaluate("BANK", "ZAR", {"FNB": "999999"})
    assert breaches == []


def test_concentration_emits_event():
    events = []
    eng = ConcentrationLimitEngine(event_sink=lambda t, p: events.append((t, p)))
    eng.set_limit("CURRENCY", "ZAR", "ZAR", "100")
    eng.evaluate("CURRENCY", "ZAR", {"ZAR": "150"})
    assert any(t == "liquidity.concentration.breach" for t, _ in events)


# ------------------------------------------------------------------- forecast
def test_forecast_ladder_chronological_and_running_balance():
    fc = LiquidityForecaster()
    events = [
        CashFlowEvent("2026-07-03", "ZAR", Decimal("-500"), "OUTFLOW"),
        CashFlowEvent("2026-07-01", "ZAR", Decimal("200"), "INFLOW"),
        CashFlowEvent("2026-07-02", "ZAR", Decimal("-100"), "OUTFLOW"),
    ]
    ladder = fc.project("ZAR", "1000", events)
    assert [p.value_date for p in ladder] == ["2026-07-01", "2026-07-02", "2026-07-03"]
    assert ladder[0].closing == Decimal("1200")
    assert ladder[1].closing == Decimal("1100")
    assert ladder[2].closing == Decimal("600")


def test_forecast_groups_same_date_flows():
    fc = LiquidityForecaster()
    events = [
        CashFlowEvent("2026-07-01", "ZAR", Decimal("200"), "INFLOW"),
        CashFlowEvent("2026-07-01", "ZAR", Decimal("-50"), "OUTFLOW"),
    ]
    ladder = fc.project("ZAR", "0", events)
    assert len(ladder) == 1
    assert ladder[0].net_flow == Decimal("150")


def test_forecast_first_shortfall():
    fc = LiquidityForecaster()
    events = [
        CashFlowEvent("2026-07-01", "ZAR", Decimal("-600"), "OUTFLOW"),
        CashFlowEvent("2026-07-02", "ZAR", Decimal("-600"), "OUTFLOW"),
    ]
    sf = fc.first_shortfall("ZAR", "1000", events, floor="0")
    assert sf is not None
    assert sf.value_date == "2026-07-02"
    assert sf.closing == Decimal("-200")


def test_forecast_ignores_other_currency():
    fc = LiquidityForecaster()
    events = [CashFlowEvent("2026-07-01", "USD", Decimal("-9999"), "OUTFLOW")]
    ladder = fc.project("ZAR", "100", events)
    assert ladder == []


# --------------------------------------------------------------------- stress
def test_scenario_factor_out_of_range():
    with pytest.raises(LiquidityRiskError):
        StressScenario("bad", inflow_haircut=Decimal("1.5"))


def test_stress_rail_outage_removes_all_inflows():
    eng = StressEngine()
    events = [
        CashFlowEvent("2026-07-01", "ZAR", Decimal("1000"), "INFLOW"),
        CashFlowEvent("2026-07-01", "ZAR", Decimal("-800"), "OUTFLOW"),
    ]
    res = eng.run("ZAR", "0", events, STANDARD_SCENARIOS["rail_outage"], floor="0")
    # inflow zeroed, outflow stays -> closing -800
    assert res.worst_closing == Decimal("-800")
    assert res.breached_floor is True


def test_stress_settlement_spike_uplifts_outflows():
    eng = StressEngine()
    events = [CashFlowEvent("2026-07-01", "ZAR", Decimal("-1000"), "OUTFLOW")]
    res = eng.run(
        "ZAR", "1500", events, STANDARD_SCENARIOS["settlement_spike"], floor="0"
    )
    # outflow 1000 * 1.25 = 1250 -> closing 250
    assert res.worst_closing == Decimal("250")
    assert res.breached_floor is False


def test_stress_delay_inflows_pushes_value_date():
    eng = StressEngine()
    scenario = StressScenario("delay", delay_inflows_to="2026-07-05")
    events = [
        CashFlowEvent("2026-07-01", "ZAR", Decimal("1000"), "INFLOW"),
        CashFlowEvent("2026-07-02", "ZAR", Decimal("-500"), "OUTFLOW"),
    ]
    res = eng.run("ZAR", "0", events, scenario, floor="0")
    # outflow on 07-02 hits before delayed inflow on 07-05 -> dip to -500
    assert res.worst_closing == Decimal("-500")
    assert res.worst_date == "2026-07-02"


def test_stress_standard_suite_runs_all():
    eng = StressEngine()
    events = [CashFlowEvent("2026-07-01", "ZAR", Decimal("100"), "INFLOW")]
    results = eng.run_standard_suite("ZAR", "0", events, floor="0")
    assert len(results) == len(STANDARD_SCENARIOS)
    assert {r.scenario for r in results} == set(STANDARD_SCENARIOS)
