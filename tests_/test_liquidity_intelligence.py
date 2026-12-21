"""Tests for the Liquidity Intelligence engine (Top-50 #12, #14, #17–#20).

Covers intraday funding control (#12), cash prediction (#14), cost optimization
(#17), buffer recommendation (#18), corridor utilization (#19) and the early
warning service (#20). Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import liquidity_intelligence as li  # noqa: E402
from liquidity_intelligence import (  # noqa: E402
    AlertSeverity,
    CashPredictor,
    FundingControlError,
    LiquidityIntelError,
    LiquidityIntelligenceEngine,
    PredictionError,
)


def _engine() -> LiquidityIntelligenceEngine:
    return LiquidityIntelligenceEngine()


# ------------------------------------------------------------- #12 funding control
def test_intraday_funding_feasible_with_pool():
    e = _engine()
    plan = e.funding.assess(
        "USD",
        balances={"SETTLEMENT_OUT": "100", "PAYROLL": "0"},
        obligations={"SETTLEMENT_OUT": "300", "PAYROLL": "200"},
        pool="1000",
    )
    # need = 200 (settle) + 200 (payroll) = 400; pool 1000 covers -> feasible.
    assert plan.total_prefund == Decimal("400")
    assert plan.feasible is True
    assert plan.total_shortfall == Decimal("0")


def test_intraday_funding_shortfall_when_pool_insufficient():
    e = _engine()
    plan = e.funding.assess(
        "USD",
        balances={"SETTLEMENT_OUT": "0"},
        obligations={"SETTLEMENT_OUT": "500"},
        pool="200",
    )
    assert plan.feasible is False
    assert plan.total_shortfall == Decimal("300")


def test_intraday_funding_cap_limits_allocation():
    e = _engine()
    plan = e.funding.assess(
        "USD",
        balances={"CORPORATE_OPS": "0"},
        obligations={"CORPORATE_OPS": "500"},
        pool="500",
        caps={"CORPORATE_OPS": "100"},
    )
    line = plan.lines[0]
    assert line.allocated == Decimal("100")
    assert line.shortfall == Decimal("400")


def test_intraday_funding_no_domains_fails_closed():
    e = _engine()
    with pytest.raises(FundingControlError):
        e.funding.assess("USD", balances={}, obligations={}, pool="0")


# ------------------------------------------------------------------ #14 prediction
def _linear_history(n: int, start: int = 100, step: int = 10):
    # deterministic increasing daily net series from 2026-01-01
    from datetime import date, timedelta

    d0 = date(2026, 1, 1)
    return [
        {
            "value_date": (d0 + timedelta(days=i)).isoformat(),
            "net": str(start + i * step),
        }
        for i in range(n)
    ]


def test_cash_prediction_trends_upward_and_labels_estimate():
    e = _engine()
    pred = e.predictor.predict("USD", _linear_history(10), horizon_days=3)
    assert pred.classification == "ESTIMATE"
    assert pred.method == "holt-linear"
    assert len(pred.points) == 3
    # strictly increasing linear series -> each predicted > previous
    vals = [p.predicted for p in pred.points]
    assert vals[0] < vals[1] < vals[2]
    # band ordering
    assert all(p.lower <= p.predicted <= p.upper for p in pred.points)


def test_cash_prediction_weekly_seasonality_when_enough_data():
    e = _engine()
    pred = e.predictor.predict("USD", _linear_history(21), horizon_days=7)
    assert pred.method == "holt+weekly-seasonality"
    assert pred.basis_points == 21


def test_cash_prediction_insufficient_history_fails_closed():
    e = _engine()
    with pytest.raises(PredictionError):
        e.predictor.predict("USD", _linear_history(1), horizon_days=3)


def test_cash_prediction_bad_horizon():
    e = _engine()
    with pytest.raises(PredictionError):
        e.predictor.predict("USD", _linear_history(5), horizon_days=0)


# ------------------------------------------------------------------ #17 cost
def test_cost_optimizer_opportunity_and_funding_cost():
    e = _engine()
    a = e.cost.analyze(
        "USD",
        idle_cash="1000000",
        borrowed="500000",
        funding_rate_bps="500",  # 5%
        opportunity_rate_bps="200",  # 2%
        sweepable="100000",
        swept="50000",
        days=365,
    )
    # idle opp = 1,000,000 * 2% * 1yr = 20,000
    assert a.idle_opportunity_cost == Decimal("20000.00")
    # funding = 500,000 * 5% = 25,000
    assert a.funding_cost == Decimal("25000.00")
    assert a.sweep_effectiveness == Decimal("0.5000")
    assert any("sweep effectiveness" in r for r in a.recommendations)


def test_cost_optimizer_swept_exceeds_sweepable_fails():
    e = _engine()
    with pytest.raises(LiquidityIntelError):
        e.cost.analyze("USD", idle_cash="0", sweepable="100", swept="200")


# ------------------------------------------------------------------ #18 buffer
def test_buffer_recommendation_covers_stress_shortfall():
    e = _engine()
    events = [
        {
            "value_date": "2026-02-01",
            "currency": "USD",
            "amount": "-800",
            "kind": "OUTFLOW",
        },
        {
            "value_date": "2026-02-02",
            "currency": "USD",
            "amount": "300",
            "kind": "INFLOW",
        },
        {
            "value_date": "2026-02-03",
            "currency": "USD",
            "amount": "-200",
            "kind": "OUTFLOW",
        },
    ]
    rec = e.buffer.recommend(
        "USD", scope="corridor:ZA-US", opening="500", events=events, floor="0"
    )
    # a stressed outflow uplift drives closing below 0 -> positive shortfall buffer
    assert rec.recommended_buffer > Decimal("0")
    assert rec.currency == "USD"
    assert rec.id.startswith("KID-BUFREC-LIQ-")


# ------------------------------------------------------------------ #19 corridor
def test_corridor_utilization_tracks_and_limits():
    e = _engine()
    e.corridors.set_limit("ZA-US", "USD", "1000")
    e.corridors.record("ZA-US", "USD", "400")
    u = e.corridors.record("ZA-US", "USD", "200")
    assert u.consumed == Decimal("600")
    assert u.headroom == Decimal("400")
    assert u.utilization_pct == Decimal("60.00")
    assert u.count == 2


def test_corridor_snapshot_lists_all():
    e = _engine()
    e.corridors.record("ZA-ZA", "ZAR", "100")
    e.corridors.set_limit("US-US", "USD", "500")
    snap = e.corridors.snapshot()
    assert len(snap) == 2


# ------------------------------------------------------------------ #20 early warning
def test_early_warning_projected_shortfall_and_funding_risk():
    e = _engine()
    plan = e.funding.assess(
        "USD",
        balances={"SETTLEMENT_OUT": "0"},
        obligations={"SETTLEMENT_OUT": "500"},
        pool="100",
    )
    events = [
        {
            "value_date": "2026-03-01",
            "currency": "USD",
            "amount": "-1000",
            "kind": "OUTFLOW",
        },
    ]
    alerts = e.early_warning.evaluate(
        "USD",
        opening="500",
        events=events,
        floor="0",
        funding_plan=plan,
    )
    kinds = {a.kind for a in alerts}
    assert "PROJECTED_SHORTFALL" in kinds
    assert "FUNDING_RISK" in kinds
    # CRITICAL alerts sort first
    assert alerts[0].severity is AlertSeverity.CRITICAL


def test_early_warning_exposure_and_buffer_gap():
    e = _engine()
    e.early_warning._concentration.set_limit("CURRENCY", "BANKX", "USD", "100")
    alerts = e.early_warning.evaluate(
        "USD",
        concentration={"BANKX": "250"},
        buffer_gap={"held": "100", "recommended": "500"},
        sweep_failures=[{"reason": "rail timeout"}],
    )
    kinds = {a.kind for a in alerts}
    assert {"EXPOSURE_BREACH", "BUFFER_GAP", "SWEEP_FAILURE"} <= kinds


def test_early_warning_clean_state_no_alerts():
    e = _engine()
    alerts = e.early_warning.evaluate("USD")
    assert alerts == []
