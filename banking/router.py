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
        # USETTL universal-settlement tiers are the primary rails (owner
        # doctrine: ALL payments are USETTL + universal settlement). External
        # correspondent rails are opt-in only — a payment must explicitly
        # carry allowExternalRails for SWIFT/WISE to be considered.
        self._rail_health = rail_health or {
            "OMEGA111": True,
            "OMEGASUPREME": True,
            "MASTERQUANTUM": True,
            "SOVEREIGN": True,
            "SWIFT": True,
            "WISE": True,
        }

    def set_rail_health(self, rail: str, healthy: bool) -> None:
        self._rail_health[rail.upper()] = healthy

    def route(self, payment: Dict[str, object]) -> List[PaymentRoute]:
        amount = Decimal(str(payment.get("amount", "0")))
        currency = str(payment.get("currency", "")).upper()
        cross_border = bool(payment.get("crossBorder", True))

        candidates: List[PaymentRoute] = []

        # USETTL tiers, strictest-first failover order. Verification refusals
        # are terminal (no cascade evasion); this order governs availability
        # failover only. The apex tier scores highest so it is always preferred.
        usettl_tiers = [
            ("OMEGA111", 100, "USETTL apex — omega111 contract verification lanes"),
            ("OMEGASUPREME", 95, "USETTL — hash-chained evidence bundle"),
            ("MASTERQUANTUM", 90, "USETTL — quantum-sovereign identity posture"),
            ("SOVEREIGN", 85, "USETTL — baseline universal settlement"),
        ]
        for tier, base_score, reason in usettl_tiers:
            if self._rail_health.get(tier, False):
                candidates.append(PaymentRoute(rail=tier, score=base_score, reason=reason))

        allow_external = bool(payment.get("allowExternalRails", False))
        if allow_external and self._rail_health.get("SWIFT", False):
            score = 90 if cross_border else 65
            if amount >= Decimal("500000"):
                score += 10
            if currency in {"USD", "EUR", "GBP"}:
                score += 5
            candidates.append(PaymentRoute(rail="SWIFT", score=score, reason="Correspondent bank rail"))

        if allow_external and self._rail_health.get("WISE", False):
            score = 75 if amount < Decimal("100000") else 50
            if currency in {"USD", "EUR", "GBP", "ZAR"}:
                score += 10
            candidates.append(PaymentRoute(rail="WISE", score=score, reason="Low-friction API rail"))

        if not candidates:
            raise RuntimeError("No healthy rails available for routing")

        return sorted(candidates, key=lambda c: c.score, reverse=True)
