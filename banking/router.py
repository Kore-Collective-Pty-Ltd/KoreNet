from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List


@dataclass
class PaymentRoute:
    rail: str
    score: int
    reason: str


class RailRouter:
    def __init__(self, rail_health: Dict[str, bool] | None = None) -> None:
        self._rail_health = rail_health or {"SWIFT": True, "WISE": True}

    def set_rail_health(self, rail: str, healthy: bool) -> None:
        self._rail_health[rail.upper()] = healthy

    def route(self, payment: Dict[str, object]) -> List[PaymentRoute]:
        amount = Decimal(str(payment.get("amount", "0")))
        currency = str(payment.get("currency", "")).upper()
        cross_border = bool(payment.get("crossBorder", True))

        candidates: List[PaymentRoute] = []

        if self._rail_health.get("SWIFT", False):
            score = 90 if cross_border else 65
            if amount >= Decimal("500000"):
                score += 10
            if currency in {"USD", "EUR", "GBP"}:
                score += 5
            candidates.append(PaymentRoute(rail="SWIFT", score=score, reason="Correspondent bank rail"))

        if self._rail_health.get("WISE", False):
            score = 75 if amount < Decimal("100000") else 50
            if currency in {"USD", "EUR", "GBP", "ZAR"}:
                score += 10
            candidates.append(PaymentRoute(rail="WISE", score=score, reason="Low-friction API rail"))

        if not candidates:
            raise RuntimeError("No healthy rails available for routing")

        return sorted(candidates, key=lambda c: c.score, reverse=True)
