"""Enhancement #18 — Instant Payments Readiness Layer.

Decides whether a specific payment can go out on a real-time / instant rail right
now, combining five readiness checks:

  1. instant rail available   — an eligible instant rail exists for the amount /
     currency / corridor (via the rail decisioning engine, urgency INSTANT);
  2. beneficiary instant-capable;
  3. rail open                — instant rails are 24/7 (operating calendar);
  4. funding available        — the settlement source is prefunded >= amount;
  5. approved                 — an operator/governance approval flag is set.

Returns a fully-explained readiness verdict; fail-closed (any failed check makes
the payment not ready). No live rail credentials required — this is the decision
layer that a bank-connectivity adapter (#5) would execute against.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .calendar import OperatingCalendarService
from .money import Money
from .routing import NoEligibleRailError, RailDecisionEngine, Urgency
from .store import LedgerStore


@dataclass
class InstantReadiness:
    ready: bool
    selected_rail: Optional[str]
    checks: Dict[str, bool]
    reasons: List[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "ready": self.ready,
            "selected_rail": self.selected_rail,
            "checks": self.checks,
            "reasons": self.reasons,
            "generated_at": self.generated_at,
        }


class InstantPaymentReadinessEngine:
    def __init__(
        self,
        routing: RailDecisionEngine,
        calendar: OperatingCalendarService,
        ledger: LedgerStore,
    ) -> None:
        self._routing = routing
        self._calendar = calendar
        self._ledger = ledger

    def assess(
        self,
        *,
        amount: Money,
        source_id: str,
        corridor: str = "",
        beneficiary_instant_capable: bool = True,
        approved: bool = False,
        now=None,
    ) -> InstantReadiness:
        checks: Dict[str, bool] = {}
        reasons: List[str] = []
        selected_rail: Optional[str] = None

        # (1) instant rail available (also covers max/amount + beneficiary capability
        # + rail-open, since decide() with urgency INSTANT enforces all of those).
        try:
            decision = self._routing.decide(
                amount=amount, corridor=corridor, urgency=Urgency.INSTANT,
                beneficiary_instant_capable=beneficiary_instant_capable, now=now,
            )
            selected_rail = decision.selected
            checks["instant_rail_available"] = True
        except NoEligibleRailError as exc:
            checks["instant_rail_available"] = False
            reasons.append(f"no eligible instant rail: {exc}")

        # (2) beneficiary capable (explicit, even though decide() also gates it).
        checks["beneficiary_instant_capable"] = beneficiary_instant_capable
        if not beneficiary_instant_capable:
            reasons.append("beneficiary is not instant-capable")

        # (3) rail open (instant rails are 24/7; verify the selected one explicitly).
        rail_open = True
        if selected_rail is not None:
            window = self._calendar.try_get(selected_rail)
            rail_open = window.is_open(now) if window is not None else False
        checks["rail_open"] = rail_open if selected_rail is not None else False
        if selected_rail is not None and not rail_open:
            reasons.append(f"selected rail '{selected_rail}' is not open")

        # (4) funding available on the settlement source (prefunded >= amount).
        balance = self._ledger.balance(source_id, amount.currency)
        funded = balance.minor >= amount.minor
        checks["funding_available"] = funded
        if not funded:
            reasons.append(
                f"source '{source_id}' under-funded: have {balance.minor}, need {amount.minor}"
            )

        # (5) approval gate.
        checks["approved"] = approved
        if not approved:
            reasons.append("payment not approved for instant execution")

        ready = all(checks.values())
        if ready:
            reasons.append(f"ready for instant execution on {selected_rail}")
        return InstantReadiness(
            ready=ready, selected_rail=selected_rail, checks=checks, reasons=reasons
        )
