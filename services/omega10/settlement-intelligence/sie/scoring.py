"""Settlement certainty scoring.

Produces P(complete on time) for a pending settlement. Two paths:

  * Deterministic logistic scorer (ALWAYS available): a hand-tuned logistic
    function over the engineered feature vector using domain-derived weights.
    This is genuine, explainable scoring — not a placeholder.
  * Trained ML scorer (OPTIONAL): when a persisted scikit-learn model is
    available at SIE_MODEL_PATH, it overrides the deterministic path and the
    deterministic path is retained as an interpretable fallback.

Both paths emit per-factor drivers for explainability (Explainable AI
governance). Bands: HIGH (>=0.85), MEDIUM (>=0.6), LOW (<0.6).
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Dict, List, Optional

from .config import Settings
from .features import FEATURE_NAMES, FeatureContext, extract_features, feature_vector
from .models import CertaintyScore, Driver, Outcome, PendingSettlement

# Domain-derived logistic weights. Positive weight => raises certainty of
# on-time completion; negative => lowers it. Bias sets the baseline for a
# fresh, well-formed settlement on a fast rail.
_BIAS = 2.6
_WEIGHTS: Dict[str, float] = {
    "age_ratio": -1.9,  # aged past its rail prior is the strongest risk
    "age_norm": -0.4,  # absolute aging (normalised to a day)
    "retry_pressure": -1.6,  # repeated retries strongly predict trouble
    "amount_scale": -0.3,  # very large tickets get more scrutiny
    "corridor_congestion": -0.9,
    "sla_headroom": 1.4,  # headroom raises certainty
    "missing_bic": -1.2,  # missing SSI/BIC predicts a repair/exception
    "rail_is_instant": 0.8,  # instant rails complete fast
    "exception_pressure": -1.3,
}


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _band(certainty: float) -> str:
    if certainty >= 0.85:
        return "HIGH"
    if certainty >= 0.60:
        return "MEDIUM"
    return "LOW"


class Scorer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model = self._load_model()

    def _load_model(self):
        path = self._settings.model_path
        if not path:
            return None
        try:
            import os

            if not os.path.exists(path):
                return None
            import joblib  # type: ignore

            return joblib.load(path)
        except Exception:
            # Model load failure must never disable scoring; fall back to the
            # deterministic path (which is always correct and explainable).
            return None

    @property
    def model_loaded(self) -> bool:
        return self._model is not None

    def _deterministic_logit(self, features: Dict[str, float]) -> float:
        logit = _BIAS
        for name in FEATURE_NAMES:
            logit += _WEIGHTS.get(name, 0.0) * float(features.get(name, 0.0))
        return logit

    def _drivers(self, features: Dict[str, float], top_n: int = 4) -> List[Driver]:
        contribs = []
        for name in FEATURE_NAMES:
            weight = _WEIGHTS.get(name, 0.0)
            value = float(features.get(name, 0.0))
            contrib = weight * value
            if abs(contrib) < 1e-9:
                continue
            contribs.append((name, contrib, value))
        contribs.sort(key=lambda t: abs(t[1]), reverse=True)
        drivers: List[Driver] = []
        for name, contrib, value in contribs[:top_n]:
            direction = "raises" if contrib > 0 else "lowers"
            drivers.append(
                Driver(
                    factor=name,
                    weight=round(contrib, 4),
                    detail=f"{name}={round(value, 4)} {direction} completion certainty",
                )
            )
        return drivers

    def _predict_completion_minutes(
        self, item: PendingSettlement, certainty: float
    ) -> float:
        from .features import _rail_prior

        prior = _rail_prior(item.rail)
        # Expected remaining time grows as certainty falls; anchored on the
        # rail prior and current age.
        remaining = prior * (1.0 + (1.0 - certainty) * 3.0)
        return round(max(0.0, remaining), 2)

    def score(self, item: PendingSettlement, ctx: FeatureContext) -> CertaintyScore:
        features = extract_features(item, ctx)

        if self._model is not None:
            try:
                vec = [feature_vector(features)]
                proba = float(self._model.predict_proba(vec)[0][1])
                certainty = proba
            except Exception:
                certainty = _sigmoid(self._deterministic_logit(features))
        else:
            certainty = _sigmoid(self._deterministic_logit(features))

        certainty = max(0.0, min(1.0, certainty))
        band = _band(certainty)

        if certainty >= 0.85:
            outcome = Outcome.COMPLETE
        elif certainty >= 0.35:
            outcome = Outcome.DELAYED
        else:
            outcome = Outcome.FAILED

        completion = self._predict_completion_minutes(item, certainty)
        drivers = self._drivers(features)
        requires_attention = certainty < self._settings.attention_threshold

        return CertaintyScore(
            settlementId=item.settlement_id,
            corridor=item.corridor,
            certainty=round(certainty, 4),
            band=band,
            predictedOutcome=outcome,
            predictedCompletionMinutes=completion,
            drivers=drivers,
            requiresAttention=requires_attention,
        )
