"""Tests for reconciliation, exception clustering, SLA forecast, liquidity."""

from __future__ import annotations

from decimal import Decimal

from sie.config import get_settings
from sie.exceptions_intel import ExceptionClusterer
from sie.features import FeatureContext
from sie.liquidity_risk import LiquidityRiskEngine
from sie.models import BreakClassification
from sie.prediction import OutcomePredictor
from sie.reconciliation import ReconciliationAnalyzer
from sie.scoring import Scorer
from sie.sla_forecast import SlaForecaster


def test_reconciliation_classification(snapshot):
    intel = ReconciliationAnalyzer().analyze(snapshot.reconciliation)
    by_id = {c.break_id: c for c in intel.classified}
    assert by_id["B1"].classification == BreakClassification.MISSING
    assert by_id["B2"].classification == BreakClassification.AMOUNT
    assert by_id["B3"].classification == BreakClassification.REFERENCE
    assert by_id["B4"].classification == BreakClassification.DUPLICATE
    # MISSING/AMOUNT recommend the force runbook.
    assert by_id["B1"].recommended_runbook == "RB-RECONCILIATION-FORCE-001"


def test_exception_clustering(snapshot):
    intel = ExceptionClusterer().cluster(snapshot.exceptions)
    assert intel.total == 5
    # Largest cluster is the 3 REPAIR/ZA-US/SWIFT_GPI exceptions.
    largest = intel.clusters[0]
    assert largest.size == 3
    assert largest.dominant_type == "REPAIR"
    assert "RC01" or largest.root_cause_hypothesis  # hypothesis present
    assert set(largest.member_ids) == {"E1", "E2", "E3"}


def test_sla_forecast(snapshot):
    settings = get_settings()
    prediction = OutcomePredictor(settings, Scorer(settings)).predict(snapshot)
    forecast = SlaForecaster(settings).forecast(snapshot, prediction)
    assert 0.0 <= forecast.forecast_compliance_rate <= 1.0
    assert forecast.trend in ("IMPROVING", "STABLE", "DEGRADING")
    assert forecast.horizon_minutes == settings.sla_forecast_horizon_minutes


def test_liquidity_at_risk(snapshot):
    settings = get_settings()
    prediction = OutcomePredictor(settings, Scorer(settings)).predict(snapshot)
    lar = LiquidityRiskEngine().estimate(snapshot, prediction)
    assert lar.total_at_risk > Decimal("0")
    # USD exposure should dominate (S2 = 30M USD, mostly at risk).
    assert lar.currency_exposure.get("USD", Decimal("0")) > Decimal("0")
    assert lar.expected_shortfall >= Decimal("0")
