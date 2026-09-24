from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import sqrt
from typing import Dict, List


@dataclass
class AnomalyScore:
    score: float
    flagged: bool
    threshold: float
    explanation: str


class TransactionAnomalyModel:
    def __init__(self, threshold: float = 3.0) -> None:
        self._threshold = threshold
        self._samples: Dict[str, List[float]] = {}

    def train(self, corridor: str, historical_amounts: List[Decimal]) -> None:
        self._samples[corridor] = [float(v) for v in historical_amounts if v > 0]

    def observe(self, corridor: str, amount: Decimal) -> None:
        self._samples.setdefault(corridor, []).append(float(amount))

    def score(self, corridor: str, amount: Decimal) -> AnomalyScore:
        series = self._samples.get(corridor, [])
        x = float(amount)

        if len(series) < 5:
            return AnomalyScore(
                score=0.0,
                flagged=False,
                threshold=self._threshold,
                explanation="Insufficient training history; defaulting to non-flagged",
            )

        mean = sum(series) / len(series)
        variance = sum((v - mean) ** 2 for v in series) / len(series)
        std_dev = sqrt(variance)
        if std_dev == 0:
            std_dev = 1.0

        z_score = abs((x - mean) / std_dev)
        flagged = z_score >= self._threshold
        direction = "above" if x > mean else "below"

        return AnomalyScore(
            score=z_score,
            flagged=flagged,
            threshold=self._threshold,
            explanation=(
                f"Amount is {direction} corridor mean; z-score={z_score:.2f}, "
                f"mean={mean:.2f}, std={std_dev:.2f}"
            ),
        )
