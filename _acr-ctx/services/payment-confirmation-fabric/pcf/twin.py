"""UniversalSettlementTransactionTwin + supporting structures
(addendum §67-§78).

The Twin is the *current* operational representation assembled from the
immutable Flight Recorder (§67). The recorder is history; the Twin is truth
now. History is never overwritten to update the Twin — rebuilding replays
events and any disagreement raises STATE_RECONSTRUCTION_MISMATCH (§81).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .convergence import ConvergenceReport, ConvergenceState
from .flightrecorder import FlightRecorder


# ---------------------------------------------------------------------------
# §67 Transaction Twin
# ---------------------------------------------------------------------------


@dataclass
class TransactionTwin:
    payment_key: str
    intended_state: str = "DELIVERY_FINAL"
    observed_state: str = "UNKNOWN"
    bank_reported_state: Optional[str] = None
    authoritative_state: str = "UNKNOWN"
    reconciled_state: str = "UNRECONCILED"
    delivery_finality_vector: Dict[str, str] = field(default_factory=dict)
    evidence_completeness: Dict[str, str] = field(default_factory=dict)
    current_exception: Optional[str] = None
    current_owner: Optional[str] = None
    next_expected_event: Optional[str] = None
    next_evidence_required: List[str] = field(default_factory=list)
    sla_state: str = "WITHIN_SLA"

    def as_dict(self) -> Dict[str, Any]:
        return {
            "paymentKey": self.payment_key,
            "intendedState": self.intended_state,
            "observedState": self.observed_state,
            "bankReportedState": self.bank_reported_state,
            "authoritativeState": self.authoritative_state,
            "reconciledState": self.reconciled_state,
            "deliveryFinalityVector": dict(self.delivery_finality_vector),
            "evidenceCompleteness": dict(self.evidence_completeness),
            "currentException": self.current_exception,
            "currentOwner": self.current_owner,
            "nextExpectedEvent": self.next_expected_event,
            "nextEvidenceRequired": list(self.next_evidence_required),
            "slaState": self.sla_state,
        }


# Causal progression used to project the next expected event (§67).
_LIFECYCLE_CHAIN = (
    "bankReceived",
    "bankAccepted",
    "settlementFinal",
    "bankGlPosted",
    "customerLedgerPosted",
    "visible",
    "available",
    "spendable",
    "sourceReconciled",
    "destinationReconciled",
    "endToEndReconciled",
)

_EVENT_FOR_LEG = {
    "bankReceived": "BANK_RECEIVED",
    "bankAccepted": "BANK_ACCEPTED",
    "settlementFinal": "SETTLEMENT_FINAL",
    "bankGlPosted": "BANK_GL_POSTED",
    "customerLedgerPosted": "CUSTOMER_LEDGER_POSTED",
    "visible": "VISIBLE",
    "available": "AVAILABLE",
    "spendable": "SPENDABLE",
    "sourceReconciled": "RECONCILED",
    "destinationReconciled": "RECONCILED",
    "endToEndReconciled": "RECONCILED",
}


def build_twin(
    payment_key: str,
    conv: Optional[ConvergenceReport],
    *,
    evidence_completeness: Optional[Mapping[str, str]] = None,
    missing_verbs: Optional[List[str]] = None,
    bank_reported: Optional[str] = None,
) -> TransactionTwin:
    twin = TransactionTwin(payment_key=payment_key)
    if conv is None:
        twin.observed_state = "UNKNOWN"
        twin.current_exception = "NO_CONVERGENCE_REPORT"
        return twin
    twin.observed_state = conv.convergence_state.value
    twin.delivery_finality_vector = dict(conv.vector)
    twin.evidence_completeness = dict(evidence_completeness or {})
    twin.bank_reported_state = bank_reported
    twin.authoritative_state = (
        "DELIVERY_FINAL"
        if conv.convergence_state == ConvergenceState.DELIVERY_FINAL
        else conv.convergence_state.value
    )
    twin.reconciled_state = (
        "RECONCILED"
        if conv.vector.get("endToEndReconciled") == "PROVEN"
        else (
            "BREAK" if conv.vector.get("endToEndReconciled") == "REFUTED" else "UNRECONCILED"
        )
    )
    twin.next_evidence_required = list(missing_verbs or conv.missing_evidence_requests)
    # next expected lifecycle event: first causal leg not yet proven
    for leg in _LIFECYCLE_CHAIN:
        if twin.delivery_finality_vector.get(leg) != "PROVEN":
            twin.next_expected_event = _EVENT_FOR_LEG[leg]
            break
    else:
        twin.next_expected_event = "CLOSED"
    if conv.violations:
        twin.current_exception = conv.violations[0].rule
        twin.current_owner = "RECONCILIATION"
    elif conv.convergence_state == ConvergenceState.CONVERGENCE_EXCEPTION:
        twin.current_exception = "CONVERGENCE_EXCEPTION"
        twin.current_owner = "OPS"
    breached = any(
        seg.get("breached") for seg in (conv.sla or {}).get("segments", {}).values()
    )
    twin.sla_state = "SLA_BREACH" if breached else "WITHIN_SLA"
    return twin


# ---------------------------------------------------------------------------
# §81 replay — reconstruct Twin state from the Flight Recorder alone
# ---------------------------------------------------------------------------


def replay_twin(recorder: FlightRecorder, persisted: Optional[TransactionTwin] = None) -> Tuple[TransactionTwin, Optional[str]]:
    """Rebuild a Twin purely from recorder events. If ``persisted`` is given
    and disagrees on vector/state, return STATE_RECONSTRUCTION_MISMATCH."""
    twin = TransactionTwin(payment_key=recorder.payment_key)
    marks = recorder.lifecycle_marks()
    if marks:
        last = list(marks.keys())[-1]
        twin.observed_state = last
        twin.authoritative_state = (
            "DELIVERY_FINAL" if "DELIVERY_FINAL" in marks else last
        )
        twin.reconciled_state = "RECONCILED" if "RECONCILED" in marks else "UNRECONCILED"
    # vector replay from the latest CONVERGENCE_EVAL snapshot
    for ev in reversed(recorder.events):
        vec = ev.payload.get("vector") if isinstance(ev.payload, Mapping) else None
        if vec:
            twin.delivery_finality_vector = dict(vec)
            break
    mismatch = None
    if persisted is not None and persisted.delivery_finality_vector:
        if persisted.delivery_finality_vector != twin.delivery_finality_vector:
            mismatch = "STATE_RECONSTRUCTION_MISMATCH"
    return twin, mismatch


# ---------------------------------------------------------------------------
# §73 Identifier Resolution Graph
# ---------------------------------------------------------------------------

_ID_FIELDS = (
    "koreId",
    "uetr",
    "endToEndId",
    "instructionId",
    "settlementId",
    "bankReference",
    "glPostingId",
    "customerLedgerEntryId",
    "statementEntryId",
    "caseId",
)


class IdentifierGraph:
    """Deterministic identifier relationships — each edge carries provenance.
    Identity is never inferred from amount (§73)."""

    def __init__(self) -> None:
        self._edges: Dict[str, Dict[str, Dict[str, str]]] = {}

    def link(self, a: str, b: str, *, how: str, evidence_ref: Optional[str] = None) -> None:
        self._edges.setdefault(a, {})[b] = {"how": how, "evidenceRef": evidence_ref}
        self._edges.setdefault(b, {})[a] = {"how": how, "evidenceRef": evidence_ref}

    def resolve(self, identifier: str, *, target_field: str) -> Optional[str]:
        return self._edges.get(identifier, {}).get(target_field, {}).get("evidenceRef")

    def neighbors(self, identifier: str) -> Dict[str, Dict[str, str]]:
        return dict(self._edges.get(identifier, {}))

    def as_dict(self) -> Dict[str, Any]:
        return {"nodes": list(self._edges.keys()), "edges": dict(self._edges)}


# ---------------------------------------------------------------------------
# §74-§75 Payment Hop Graph — correspondent-chain observability
# ---------------------------------------------------------------------------

HOP_STATES = ("sent", "received", "accepted", "forwarded", "settled", "rejected", "returned", "unknown")


class PaymentHopGraph:
    """SOURCE_BANK → CORRESPONDENT_i → DESTINATION_BANK. Destination silence
    is not a destination failure while the payment is still upstream (§74)."""

    def __init__(self, hops: List[str]) -> None:
        self.hops = hops
        self.state: Dict[str, str] = {h: "unknown" for h in hops}

    def mark(self, hop: str, state: str) -> None:
        if hop not in self.state:
            raise KeyError(f"unknown hop {hop}")
        if state not in HOP_STATES:
            raise ValueError(f"bad hop state {state}")
        self.state[hop] = state

    @property
    def last_confirmed_hop(self) -> Optional[str]:
        confirmed = ("received", "accepted", "forwarded", "settled")
        last = None
        for h in self.hops:
            if self.state[h] in confirmed:
                last = h
            else:
                break
        return last

    def first_unconfirmed(self) -> Optional[str]:
        for h in self.hops:
            if self.state[h] not in ("received", "accepted", "forwarded", "settled"):
                return h
        return None


# ---------------------------------------------------------------------------
# §76 suspense/repair + §77 return/reversal lifecycles
# ---------------------------------------------------------------------------

REPAIR_STATES = ("SUSPENSE", "REPAIR_QUEUE", "UNALLOCATED", "MANUAL_REPAIR", "POSTING_QUEUE", "EXCEPTION_QUEUE")


def classify_repair(queue_state: Optional[str]) -> Optional[str]:
    """Value in a repair queue is PAYMENT_IN_REPAIR — never 'lost', never
    'delivered' (§76)."""
    if queue_state and str(queue_state).upper() in REPAIR_STATES:
        return "PAYMENT_IN_REPAIR"
    return None


RETURN_LIFECYCLE = (
    "RETURN_REQUESTED",
    "RETURN_ACCEPTED",
    "RETURN_SETTLED",
    "REVERSAL_REQUESTED",
    "REVERSAL_ACCEPTED",
    "REVERSAL_SETTLED",
)


class ReturnReversalTracker:
    """§77 — a DELIVERY_FINAL payment can still acquire a separate
    return/reversal lifecycle; original delivery evidence is never erased."""

    def __init__(self) -> None:
        self._state: Dict[str, str] = {}

    def advance(self, payment_key: str, to_state: str) -> bool:
        if to_state not in RETURN_LIFECYCLE:
            return False
        cur = self._state.get(payment_key)
        if cur is not None and RETURN_LIFECYCLE.index(to_state) <= RETURN_LIFECYCLE.index(cur):
            return False
        self._state[payment_key] = to_state
        return True

    def state(self, payment_key: str) -> Optional[str]:
        return self._state.get(payment_key)


# ---------------------------------------------------------------------------
# §78 GlobalDuplicateValueGuard
# ---------------------------------------------------------------------------


class GlobalDuplicateValueGuard:
    """Before any new financial submission after an exception, verify across
    all evidence planes that the original is authoritatively dead.
    Ambiguity → DO_NOT_RESUBMIT / MANUAL_REVIEW. This guard is observational —
    it decides nothing financial, it only vets whether resubmission MAY be
    proposed to the governed workflow."""

    def check(
        self,
        *,
        bank_accepted: str,
        settlement_final: str,
        value_movement_observed: bool,
        ambiguous_acceptance: bool,
        outstanding_events: bool = False,
    ) -> Dict[str, Any]:
        if value_movement_observed or settlement_final == "PROVEN":
            return {
                "decision": "DO_NOT_RESUBMIT",
                "reason": "VALUE_MOVEMENT_OR_SETTLEMENT_PROVEN",
                "blockingEvidence": "settlement/value movement observed",
            }
        if bank_accepted == "PROVEN":
            return {
                "decision": "DO_NOT_RESUBMIT",
                "reason": "BANK_ACCEPTANCE_PROVEN",
            }
        if ambiguous_acceptance or bank_accepted == "UNOBSERVED" or outstanding_events:
            return {
                "decision": "MANUAL_REVIEW",
                "reason": "ORIGINAL_STATE_AMBIGUOUS_NEVER_AUTO_RESEND",
            }
        if bank_accepted == "REFUTED" and settlement_final != "PROVEN":
            return {
                "decision": "SAFE_TO_PROPOSE",
                "reason": "ORIGINAL_TRANSACTION_NOT_FINANCIALLY_ACCEPTED",
            }
        return {"decision": "MANUAL_REVIEW", "reason": "INSUFFICIENT_EVIDENCE"}
