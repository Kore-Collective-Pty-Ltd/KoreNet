from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, Set


@dataclass
class PreclearanceDecision:
    approved: bool
    risk_score: int
    reasons: List[str]


class PreclearanceEngine:
    def __init__(
        self,
        sanctions_entities: Optional[Set[str]] = None,
        blocked_countries: Optional[Set[str]] = None,
        corridor_limits: Optional[Dict[str, Decimal]] = None,
    ) -> None:
        self._sanctions_entities = {e.upper() for e in (sanctions_entities or set())}
        self._blocked_countries = {c.upper() for c in (blocked_countries or set())}
        self._corridor_limits = corridor_limits or {}

    def evaluate(self, payment: Dict[str, object]) -> PreclearanceDecision:
        reasons: List[str] = []
        risk_score = 0

        amount = Decimal(str(payment.get("amount", "0")))
        if amount <= 0:
            reasons.append("Amount must be greater than zero")
            risk_score += 100

        debtor = str(payment.get("debtorName", "")).upper()
        creditor = str(payment.get("creditorName", "")).upper()
        if debtor in self._sanctions_entities or creditor in self._sanctions_entities:
            reasons.append("Sanctions hit detected")
            risk_score += 100

        debtor_country = str(payment.get("debtorCountry", "")).upper()
        creditor_country = str(payment.get("creditorCountry", "")).upper()
        if debtor_country in self._blocked_countries or creditor_country in self._blocked_countries:
            reasons.append("Blocked jurisdiction detected")
            risk_score += 100

        corridor = str(payment.get("corridor", ""))
        limit = self._corridor_limits.get(corridor)
        if limit is not None and amount > limit:
            reasons.append(f"Corridor limit exceeded: {amount} > {limit}")
            risk_score += 60

        if amount >= Decimal("1000000"):
            risk_score += 20
            reasons.append("High-value transfer requires manual attestation")

        approved = risk_score < 100
        return PreclearanceDecision(approved=approved, risk_score=risk_score, reasons=reasons)
