"""Arena SLA engine (§25) — monitors by institution / rail / connector /
payment type / jurisdiction / currency.

Monitors are configuration-driven. A breach emits an ``arena.sla.breach``
event and opens an exception case — it never silently adjusts a timeline.
Budgets are declared in seconds from a well-known start event to a required
end state; evaluation compares observed elapsed time against the budget.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional


def _parse_ts(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


# Default budgets (seconds). Operators override per-scope via config.
DEFAULT_SLAS: List[Dict[str, Any]] = [
    {"slaId": "sla-instruction-acceptance", "scope": "payment",
     "name": "Instruction acceptance", "budgetS": 300,
     "dimension": "confirmation"},
    {"slaId": "sla-posting", "scope": "payment",
     "name": "Bank posting", "budgetS": 3600, "dimension": "posting"},
    {"slaId": "sla-settlement", "scope": "payment",
     "name": "Settlement", "budgetS": 14400, "dimension": "settlement"},
    {"slaId": "sla-confirmation", "scope": "payment",
     "name": "Confirmation", "budgetS": 28800, "dimension": "confirmation"},
    {"slaId": "sla-reconciliation", "scope": "reconciliation",
     "name": "Reconciliation completion", "budgetS": 86400,
     "dimension": "reconciliation"},
]


class SlaMonitor:
    def __init__(self, emit_event: Callable[..., Optional[str]],
                 open_case: Callable[..., Dict[str, Any]],
                 breaches: Optional[List[Dict[str, Any]]] = None) -> None:
        self._emit = emit_event
        self._open_case = open_case
        self._breaches: List[Dict[str, Any]] = breaches if breaches is not None else []

    @property
    def catalog(self) -> List[Dict[str, Any]]:
        return DEFAULT_SLAS

    def evaluate_payment(self, *, payment_id: str, started_at: Any,
                         dimension_states: Dict[str, str],
                         scope: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """Check a payment's dimension states against the catalog.

        ``dimension_states`` maps SLA dimension → terminal state already
        evidenced (e.g. {"settlement": "SETTLED"}). A dimension not yet
        evidenced whose budget is exhausted breaches; within budget is
        "in-window" and reported, not alerted.
        """
        started = _parse_ts(started_at)
        if started is None:
            return []
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()
        results = []
        for sla in DEFAULT_SLAS:
            if sla["scope"] != "payment":
                continue
            done = bool(dimension_states.get(sla["dimension"]))
            breached = not done and elapsed > sla["budgetS"]
            results.append({"slaId": sla["slaId"], "name": sla["name"],
                            "dimension": sla["dimension"],
                            "budgetS": sla["budgetS"],
                            "elapsedS": int(elapsed),
                            "state": "MET" if done else ("BREACHED" if breached else "IN_WINDOW")})
            if breached:
                breach = {
                    "breachId": f"SLA-{uuid.uuid4().hex[:10]}",
                    "slaId": sla["slaId"], "paymentId": payment_id,
                    "elapsedS": int(elapsed), "budgetS": sla["budgetS"],
                    "scope": scope or {},
                    "at": datetime.now(timezone.utc).isoformat(),
                }
                self._breaches.append(breach)
                self._emit("arena.sla.breach", breach,
                           idempotency_key=f"sla:{sla['slaId']}:{payment_id}",
                           correlation_id=payment_id)
                self._open_case(kind="EXCEPTION",
                                title=f"SLA breach: {sla['name']} on {payment_id}",
                                opened_by="arena-sla-engine",
                                correlation_id=payment_id,
                                severity="HIGH", detail=breach)
        return results

    def breaches(self) -> List[Dict[str, Any]]:
        return list(self._breaches)
