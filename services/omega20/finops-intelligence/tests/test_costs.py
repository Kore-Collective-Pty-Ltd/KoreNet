"""Tests for cost-anomaly, budget-forecast, and commitment analysis."""

from __future__ import annotations

from decimal import Decimal

from fin.costs import analyze_commitments, detect_anomalies, forecast_budgets
from fin.models import Severity


def test_anomaly_detected(settings, costs):
    anomalies = detect_anomalies(costs, settings)
    assert anomalies
    # The 500 spike vs ~105 median -> ratio ~4.7 -> CRITICAL.
    top = anomalies[0]
    assert top.actual == Decimal("500.00")
    assert top.severity == Severity.CRITICAL
    assert top.deviation_ratio >= settings.anomaly_ratio


def test_no_anomaly_when_flat(settings):
    from datetime import date

    from fin.models import CostRecord

    flat = [
        CostRecord(service="s", day=date(2026, 7, i + 1), amount=Decimal("100"))
        for i in range(5)
    ]
    assert detect_anomalies(flat, settings) == []


def test_anomaly_needs_min_history(settings):
    from datetime import date

    from fin.models import CostRecord

    two = [
        CostRecord(service="s", day=date(2026, 7, 1), amount=Decimal("10")),
        CostRecord(service="s", day=date(2026, 7, 2), amount=Decimal("1000")),
    ]
    # < 3 records -> skipped.
    assert detect_anomalies(two, settings) == []


def test_budget_breach_forecast(settings, budgets):
    statuses = forecast_budgets(budgets)
    by_scope = {s.scope: s for s in statuses}
    # 600 by day 10 -> run-rate 60/day * 30 = 1800 > 1000.
    assert by_scope["sub-prod"].forecast_end_of_month == Decimal("1800.00")
    assert by_scope["sub-prod"].breach_forecast is True
    assert by_scope["sub-dev"].breach_forecast is False


def test_commitment_gap(settings, commitments):
    gaps = analyze_commitments(commitments, settings)
    assert gaps
    g = gaps[0]
    assert abs(g.coverage - 0.4) < 1e-6
    assert g.recommended_commitment == Decimal("600.00")


def test_commitment_no_gap_when_covered(settings):
    from fin.models import Commitment

    good = [
        Commitment(scope="s", coveredSpend=Decimal("900"), onDemandSpend=Decimal("100"))
    ]
    # 90% coverage >= 0.7 floor -> no gap.
    assert analyze_commitments(good, settings) == []
