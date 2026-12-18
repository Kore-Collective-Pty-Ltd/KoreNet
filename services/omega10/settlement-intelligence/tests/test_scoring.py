"""Tests for the deterministic certainty scorer and outcome predictor."""

from __future__ import annotations

from sie.config import get_settings
from sie.features import FeatureContext
from sie.models import Outcome
from sie.prediction import OutcomePredictor
from sie.scoring import Scorer


def test_healthy_settlement_scores_high(snapshot):
    scorer = Scorer(get_settings())
    ctx = FeatureContext.from_snapshot(snapshot)
    # S3 is a fresh SEPA_INSTANT with headroom and a BIC.
    score = scorer.score(snapshot.pending.items[2], ctx)
    assert score.certainty >= 0.85
    assert score.band == "HIGH"
    assert score.predicted_outcome == Outcome.COMPLETE
    assert not score.requires_attention


def test_troubled_settlement_scores_low(snapshot):
    scorer = Scorer(get_settings())
    ctx = FeatureContext.from_snapshot(snapshot)
    # S2 is old, retried 3x, missing BIC on a slow rail.
    score = scorer.score(snapshot.pending.items[1], ctx)
    assert score.certainty < 0.6
    assert score.band == "LOW"
    assert score.predicted_outcome in (Outcome.DELAYED, Outcome.FAILED)
    assert score.requires_attention
    assert score.drivers  # explainability present


def test_drivers_sum_direction(snapshot):
    scorer = Scorer(get_settings())
    ctx = FeatureContext.from_snapshot(snapshot)
    score = scorer.score(snapshot.pending.items[1], ctx)
    # The worst driver should be a negative (certainty-lowering) factor.
    assert score.drivers[0].weight < 0


def test_outcome_prediction_aggregates(snapshot):
    predictor = OutcomePredictor(get_settings(), Scorer(get_settings()))
    prediction = predictor.predict(snapshot)
    assert prediction.scored == 4
    assert prediction.complete + prediction.delayed + prediction.failed == 4
    assert 0.0 <= prediction.mean_certainty <= 1.0
    # At-risk value must be > 0 because S2 (30M) is clearly troubled.
    assert prediction.at_risk_value > 0
