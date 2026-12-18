"""Settlement outcome prediction — batch scoring across the pending queue."""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .features import FeatureContext
from .models import (
    CertaintyScore,
    ObservabilitySnapshot,
    Outcome,
    OutcomePrediction,
)
from .scoring import Scorer


class OutcomePredictor:
    def __init__(self, settings: Settings, scorer: Scorer) -> None:
        self._settings = settings
        self._scorer = scorer

    def predict(self, snap: ObservabilitySnapshot) -> OutcomePrediction:
        ctx = FeatureContext.from_snapshot(snap)
        scores: List[CertaintyScore] = []
        if snap.pending:
            for item in snap.pending.items:
                scores.append(self._scorer.score(item, ctx))

        complete = sum(1 for s in scores if s.predicted_outcome == Outcome.COMPLETE)
        delayed = sum(1 for s in scores if s.predicted_outcome == Outcome.DELAYED)
        failed = sum(1 for s in scores if s.predicted_outcome == Outcome.FAILED)
        mean_certainty = (
            round(sum(s.certainty for s in scores) / len(scores), 4) if scores else 1.0
        )

        # At-risk value = notional of settlements predicted DELAYED or FAILED.
        at_risk = Decimal("0")
        if snap.pending:
            by_id = {i.settlement_id: i.amount for i in snap.pending.items}
            for s in scores:
                if s.predicted_outcome != Outcome.COMPLETE:
                    at_risk += by_id.get(s.settlement_id, Decimal("0"))

        return OutcomePrediction(
            window=snap.window,
            scored=len(scores),
            complete=complete,
            delayed=delayed,
            failed=failed,
            meanCertainty=mean_certainty,
            atRiskValue=at_risk,
            scores=scores,
        )
