"""Payment Digital Twin assembly (§16) + authority-graded display (§18).

Arena composes twins from upstream evidence — PCF twin, convergence vector,
ledger-truth decision, ledger events — and derives a *display* state that is
authority-gated:

    level >= display_level_final    → FINAL
    level >= display_level_credited → CREDITED
    level >= display_level_settled  → SETTLED
    otherwise                       → PENDING_EXTERNAL_CONFIRMATION
                                      (the last evidenced internal state is
                                      shown separately, never promoted)

A lower-authority event can never masquerade as a higher-authority one:
``displayState`` is the floor of what the evidence actually proves, and
``evidenceGrade`` exposes the source class per §18's visual-distinction rule.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .config import ArenaConfig
from .upstreams import Upstreams

# Authority-level → evidence-grade label shown to the operator (§18).
_EVIDENCE_GRADES = [
    (9, "RECONCILED_FINAL"),
    (8, "BENEFICIARY_CREDIT"),
    (7, "EXTERNAL_CLEARING"),
    (6, "BANK_LEDGER"),
    (5, "BANK_LEDGER_OBSERVED"),
    (4, "BANK_POSTING_ADAPTER"),
    (3, "BANK_AGENT"),
    (2, "CONNECTOR_ACK"),
    (1, "KORENET_SUBMITTED"),
    (0, "KORENET_INTERNAL"),
]

_TERMINAL_ABOVE = {  # display states that require a minimum authority level
    "SETTLED": "display_level_settled",
    "CREDITED": "display_level_credited",
    "AVAILABLE": "display_level_credited",
    "RECONCILED": "display_level_final",
    "FINAL": "display_level_final",
}


def _grade(level: int) -> str:
    for threshold, label in _EVIDENCE_GRADES:
        if level >= threshold:
            return label
    return "KORENET_INTERNAL"


def display_state(decision: Optional[Dict[str, Any]], cfg: ArenaConfig) -> Dict[str, Any]:
    """§18 — the only place Arena decides what a payment is *called*."""
    if not decision:
        return {"displayState": "NO_EVIDENCE",
                "evidenceGrade": "NONE",
                "authorityLevel": None,
                "lastEvidencedState": None,
                "note": "No ledger-truth decision returned for this subject."}

    level = int(decision.get("authorityLevel") or decision.get("authority_level") or 0)
    current = str(decision.get("currentState") or decision.get("current_state") or "").upper() or None
    finality = str(decision.get("finalityState") or decision.get("finality_state") or "").upper()

    def _allowed(state: str) -> bool:
        req = _TERMINAL_ABOVE.get(state)
        return req is None or level >= getattr(cfg, req)

    if current and _allowed(current):
        shown = current
    elif finality == "FINAL" and _allowed("FINAL"):
        shown = "FINAL"
    elif level >= cfg.display_level_credited:
        shown = "CREDITED"
    elif level >= cfg.display_level_settled:
        shown = "SETTLED"
    else:
        shown = "PENDING_EXTERNAL_CONFIRMATION"

    return {
        "displayState": shown,
        "evidenceGrade": _grade(level),
        "authorityLevel": level,
        "lastEvidencedState": current,
        "conflicts": decision.get("conflicts") or [],
        "outstandingEvidence": decision.get("outstandingEvidence")
                               or decision.get("outstanding_evidence") or [],
        "recommendedAction": decision.get("recommendedAction")
                             or decision.get("recommended_action"),
        "note": (None if shown != "PENDING_EXTERNAL_CONFIRMATION"
                 else "Evidence does not meet the authority threshold for a "
                      "stronger display state."),
    }


def assemble_twin(payment_id: str, upstreams: Upstreams,
                  cfg: ArenaConfig) -> Dict[str, Any]:
    """§16 — pull every evidence surface, degrade each leg independently."""
    twin = upstreams.payment_twin(payment_id)
    convergence = upstreams.payment_convergence(payment_id)
    truth = upstreams.payment_ledger_truth(payment_id)
    events = upstreams.ledger_events(payment_id=payment_id)

    decision = truth.get("data") if truth.get("available") else None
    display = display_state(decision, cfg)

    timeline: List[Dict[str, Any]] = []
    for e in ((events.get("data") or {}).get("events")
              if isinstance(events.get("data"), dict) else events.get("data") or []):
        timeline.append({
            "at": e.get("receivedTimestamp") or e.get("eventTimestamp"),
            "type": e.get("eventType"),
            "source": e.get("sourceSystem") or e.get("sourceAgent"),
            "authorityLevel": e.get("sourceAuthorityLevel"),
            "state": e.get("settlementState") or e.get("confirmationState"),
        })
    timeline.sort(key=lambda t: t.get("at") or "")

    return {
        "paymentId": payment_id,
        "display": display,
        "legs": {
            "twin": _leg(twin),
            "convergence": _leg(convergence),
            "ledgerTruth": _leg(truth),
            "ledgerEvents": _leg(events),
        },
        "timeline": timeline,
        "integrity": {
            "fakeFinality": False,
            "policy": ("Display state is floored at the highest authority level "
                       "the evidence set actually proves."),
        },
    }


def _leg(result: Dict[str, Any]) -> Dict[str, Any]:
    return {"available": bool(result.get("available")),
            "data": result.get("data"),
            "error": result.get("error")}
