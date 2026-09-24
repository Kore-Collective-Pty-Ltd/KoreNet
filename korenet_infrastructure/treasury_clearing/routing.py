"""Enhancement #17 — Payment Eligibility & Rail Decisioning.

Selects the best rail for a movement given amount, currency, corridor, urgency,
beneficiary attributes and *real-time* rail availability (via the Operating
Calendar #22). Produces a ranked, fully-explained decision: every candidate
carries the reason it was accepted or rejected, so the choice is auditable.

Scoring (higher is better) balances:
  * urgency vs instant capability and remaining cutoff runway,
  * cost (lower fee/liquidity drag scores higher),
  * same-day value date preference.
Ineligible rails are never selected; if nothing is eligible the engine fails
closed with a typed error rather than guessing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set

from .calendar import OperatingCalendarService, utcnow
from .errors import TreasuryClearingError
from .money import Money

class Urgency(str, Enum):
    INSTANT = "INSTANT"
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


class NoEligibleRailError(TreasuryClearingError):
    code = "NO_ELIGIBLE_RAIL"
    category = "settlement"


@dataclass
class Rail:
    name: str
    currencies: Set[str]
    min_minor: int = 0
    max_minor: Optional[int] = None
    instant: bool = False
    supports_corridors: Optional[Set[str]] = None  # None = all corridors
    # cost model in basis points + fixed fee (minor units) — lower is better
    fee_bps: int = 0
    fixed_fee_minor: int = 0

    def supports(self, currency: str, corridor: str) -> bool:
        if currency.upper() not in {c.upper() for c in self.currencies}:
            return False
        if self.supports_corridors is not None and corridor:
            return corridor.upper() in {c.upper() for c in self.supports_corridors}
        return True

    def cost_minor(self, amount: Money) -> int:
        return self.fixed_fee_minor + (amount.minor * self.fee_bps) // 10000

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "currencies": sorted(self.currencies),
            "min_minor": self.min_minor,
            "max_minor": self.max_minor,
            "instant": self.instant,
            "supports_corridors": sorted(self.supports_corridors) if self.supports_corridors else None,
            "fee_bps": self.fee_bps,
            "fixed_fee_minor": self.fixed_fee_minor,
        }


@dataclass
class RailDecision:
    selected: Optional[str]
    ranked: List[dict] = field(default_factory=list)
    rejected: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"selected": self.selected, "ranked": self.ranked, "rejected": self.rejected}


class RailDecisionEngine:
    def __init__(self, calendar: OperatingCalendarService) -> None:
        self._calendar = calendar
        self._rails: Dict[str, Rail] = {}
        self._install_defaults()

    def _install_defaults(self) -> None:
        self.register(Rail("PAYSHAP", {"ZAR"}, max_minor=300_000_00, instant=True, fee_bps=0, fixed_fee_minor=50))
        self.register(Rail("SAMOS_RTGS", {"ZAR"}, min_minor=100_00, fee_bps=1, fixed_fee_minor=500))
        self.register(Rail("EFT", {"ZAR"}, max_minor=5_000_000_00, fee_bps=0, fixed_fee_minor=100))
        self.register(Rail("SWIFT_GPI", {"USD", "EUR", "GBP", "ZAR"}, min_minor=100_00, fee_bps=5, fixed_fee_minor=2500))
        self.register(Rail("RTP", {"USD", "EUR"}, max_minor=1_000_000_00, instant=True, fee_bps=0, fixed_fee_minor=25))

    def register(self, rail: Rail) -> Rail:
        self._rails[rail.name] = rail
        return rail

    def rails(self) -> List[Rail]:
        return list(self._rails.values())

    def decide(
        self,
        *,
        amount: Money,
        corridor: str = "",
        urgency: Urgency = Urgency.NORMAL,
        beneficiary_instant_capable: bool = True,
        now: Optional[datetime] = None,
    ) -> RailDecision:
        ranked: List[dict] = []
        rejected: List[dict] = []

        for rail in self._rails.values():
            reason = self._ineligibility_reason(
                rail, amount, corridor, urgency, beneficiary_instant_capable, now
            )
            if reason is not None:
                rejected.append({"rail": rail.name, "reason": reason})
                continue
            score, rationale = self._score(rail, amount, urgency, now)
            ranked.append(
                {
                    "rail": rail.name,
                    "score": score,
                    "cost_minor": rail.cost_minor(amount),
                    "value_date": self._calendar.value_date(rail.name, now).isoformat(),
                    "instant": rail.instant,
                    "rationale": rationale,
                }
            )

        ranked.sort(key=lambda r: (-r["score"], r["cost_minor"], r["rail"]))
        if not ranked:
            raise NoEligibleRailError(
                f"no eligible rail for {amount} corridor='{corridor}' urgency={urgency.value}; "
                f"rejected: {rejected}"
            )
        return RailDecision(selected=ranked[0]["rail"], ranked=ranked, rejected=rejected)

    # ── internals ───────────────────────────────────────────────────────
    def _ineligibility_reason(
        self, rail: Rail, amount: Money, corridor: str, urgency: Urgency,
        beneficiary_instant_capable: bool, now: Optional[datetime],
    ) -> Optional[str]:
        if not rail.supports(amount.currency, corridor):
            return f"unsupported currency/corridor ({amount.currency}/{corridor or '*'})"
        if amount.minor < rail.min_minor:
            return f"below min ({amount.minor} < {rail.min_minor})"
        if rail.max_minor is not None and amount.minor > rail.max_minor:
            return f"above max ({amount.minor} > {rail.max_minor})"
        window = self._calendar.try_get(rail.name)
        if window is None:
            return "no operating window registered"
        if not window.is_open(now):
            return "rail closed (outside operating window)"
        if urgency is Urgency.INSTANT:
            if not rail.instant:
                return "urgency INSTANT but rail is not instant"
            if not beneficiary_instant_capable:
                return "beneficiary not instant-capable"
        return None

    def _score(self, rail: Rail, amount: Money, urgency: Urgency, now: Optional[datetime]):
        rationale: List[str] = []
        score = 100.0

        # Urgency alignment.
        if urgency in (Urgency.INSTANT, Urgency.HIGH):
            if rail.instant:
                score += 60
                rationale.append("instant rail matches high urgency (+60)")
            else:
                runway = self._calendar.get(rail.name).minutes_to_cutoff(now)
                if runway is not None:
                    score += min(30, runway / 10)
                    rationale.append(f"cutoff runway {runway}m (+{min(30, runway/10):.0f})")
                else:
                    score -= 40
                    rationale.append("past cutoff — next-day value (-40)")
        else:
            if not rail.instant:
                score += 20
                rationale.append("batch/RTGS fits non-urgent flow (+20)")

        # Cost: cheaper scores higher (up to +40).
        cost = rail.cost_minor(amount)
        cost_penalty = min(40, cost / max(1, amount.minor) * 10000)  # bps-scaled
        score -= cost_penalty
        rationale.append(f"cost {cost} minor (-{cost_penalty:.1f})")

        # Same-day value preference.
        window = self._calendar.get(rail.name)
        ref = now or utcnow()
        if window.value_date(ref) == ref.date():
            score += 15
            rationale.append("same-day value date (+15)")

        return round(score, 3), rationale
