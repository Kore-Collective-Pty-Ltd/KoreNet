"""Liquidity-at-risk estimation.

Estimates the notional value at risk of not settling on time, decomposed by
currency and corridor, plus an expected-shortfall (conditional tail) figure.
Uses the certainty-scored pending queue: each settlement contributes its
notional weighted by its probability of NOT completing (1 - certainty). This
is a read-only risk view — SIE never moves liquidity.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .models import (
    LiquidityAtRisk,
    ObservabilitySnapshot,
    Outcome,
    OutcomePrediction,
)


def _q(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


class LiquidityRiskEngine:
    def __init__(self, confidence_level: float = 0.95) -> None:
        self._confidence = confidence_level

    def estimate(
        self, snap: ObservabilitySnapshot, prediction: OutcomePrediction
    ) -> LiquidityAtRisk:
        items = {
            i.settlement_id: i for i in (snap.pending.items if snap.pending else [])
        }

        currency_exposure: Dict[str, Decimal] = {}
        corridor_exposure: Dict[str, Decimal] = {}
        weighted_losses: List[Decimal] = []
        total_at_risk = Decimal("0")

        for score in prediction.scores:
            item = items.get(score.settlement_id)
            if item is None:
                continue
            fail_prob = Decimal(str(round(1.0 - score.certainty, 6)))
            exposure = item.amount * fail_prob
            total_at_risk += exposure
            currency_exposure[item.currency] = (
                currency_exposure.get(item.currency, Decimal("0")) + exposure
            )
            corridor_exposure[item.corridor] = (
                corridor_exposure.get(item.corridor, Decimal("0")) + exposure
            )
            if score.predicted_outcome != Outcome.COMPLETE:
                weighted_losses.append(item.amount)

        # Expected shortfall (ES) at the confidence level = mean of the worst
        # (1 - c) tail of at-risk notionals.
        expected_shortfall = Decimal("0")
        if weighted_losses:
            weighted_losses.sort(reverse=True)
            tail_size = max(
                1, int(round(len(weighted_losses) * (1.0 - self._confidence)))
            )
            tail = weighted_losses[:tail_size]
            expected_shortfall = sum(tail, Decimal("0")) / Decimal(len(tail))

        return LiquidityAtRisk(
            window=snap.window,
            currencyExposure={k: _q(v) for k, v in currency_exposure.items()},
            corridorExposure={k: _q(v) for k, v in corridor_exposure.items()},
            totalAtRisk=_q(total_at_risk),
            expectedShortfall=_q(expected_shortfall),
            confidenceLevel=self._confidence,
        )
