# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Ledger Truth Engine — LedgerTruthDecision over potentially conflicting
evidence (§9), the payment confirmation lifecycle (§12) and the
no-fake-finality display rule (§18).

Rules
-----
* A lifecycle state is AUTHORITATIVE only when at least one event claiming it
  carries ``SourceAuthorityLevel >= REQUIRED_AUTHORITY[state]``.
* ObservedState (highest state anything claims) and AuthoritativeState
  (highest state evidence proves) are always both returned. When they differ
  the display label is ``PENDING EXTERNAL CONFIRMATION``.
* With no event at or above BANK_LEDGER_OBSERVATION the decision says
  ``AWAITING AUTHORITATIVE EVIDENCE`` — it never fills the gap.
* Contradictory evidence at bank level or above → INVESTIGATION_REQUIRED.
* FINAL requires CREDITED (>=8) *and* an internal RECONCILED_FINAL (9) event.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .ledger_live import AuthorityLevel, EvidenceType, LedgerEvent, LedgerEventType

L = AuthorityLevel
ET = LedgerEventType

AWAITING = "AWAITING AUTHORITATIVE EVIDENCE"
PENDING_EXTERNAL = "PENDING EXTERNAL CONFIRMATION"


class Lifecycle(str, Enum):
    CREATED = "CREATED"
    VALIDATED = "VALIDATED"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    POSTED = "POSTED"
    IN_CLEARING = "IN_CLEARING"
    SETTLED = "SETTLED"
    CREDITED = "CREDITED"
    AVAILABLE = "AVAILABLE"
    RECONCILED = "RECONCILED"
    FINAL = "FINAL"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    RETURNED = "RETURNED"
    REVERSED = "REVERSED"
    ON_HOLD = "ON_HOLD"
    INVESTIGATION_REQUIRED = "INVESTIGATION_REQUIRED"


POSITIVE_ORDER: Sequence[Lifecycle] = (
    Lifecycle.CREATED,
    Lifecycle.VALIDATED,
    Lifecycle.AUTHORIZED,
    Lifecycle.SUBMITTED,
    Lifecycle.ACCEPTED,
    Lifecycle.POSTED,
    Lifecycle.IN_CLEARING,
    Lifecycle.SETTLED,
    Lifecycle.CREDITED,
    Lifecycle.AVAILABLE,
    Lifecycle.RECONCILED,
    Lifecycle.FINAL,
)
_RANK = {s: i for i, s in enumerate(POSITIVE_ORDER)}

#: Minimum source authority for a state to be AUTHORITATIVE.
REQUIRED_AUTHORITY: Dict[Lifecycle, AuthorityLevel] = {
    Lifecycle.CREATED: L.KORENET_INTENT,
    Lifecycle.VALIDATED: L.KORENET_INTENT,
    Lifecycle.AUTHORIZED: L.KORENET_INTENT,
    Lifecycle.SUBMITTED: L.INSTRUCTION_SUBMITTED,
    Lifecycle.ACCEPTED: L.CONNECTOR_ACK,
    Lifecycle.POSTED: L.BANK_LEDGER_OBSERVATION,
    Lifecycle.IN_CLEARING: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    Lifecycle.SETTLED: L.CLEARING_SETTLEMENT_CONFIRMATION,
    Lifecycle.CREDITED: L.DESTINATION_CREDIT_EVIDENCE,
    Lifecycle.AVAILABLE: L.DESTINATION_CREDIT_EVIDENCE,
    Lifecycle.RECONCILED: L.RECONCILED_FINAL,
    Lifecycle.FINAL: L.RECONCILED_FINAL,
    Lifecycle.REJECTED: L.CONNECTOR_ACK,
    Lifecycle.FAILED: L.KORENET_INTENT,
    Lifecycle.RETURNED: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    Lifecycle.REVERSED: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    Lifecycle.ON_HOLD: L.KORENET_INTENT,
}

#: States the UI may never show unless authoritative (§18).
GUARDED_STATES = frozenset({Lifecycle.SETTLED, Lifecycle.CREDITED, Lifecycle.AVAILABLE, Lifecycle.RECONCILED, Lifecycle.FINAL})

_EVENT_TO_STATE: Dict[str, Lifecycle] = {
    ET.INSTRUCTION_CREATED.value: Lifecycle.CREATED,
    ET.VALIDATED.value: Lifecycle.VALIDATED,
    ET.AUTHORIZED.value: Lifecycle.AUTHORIZED,
    ET.SUBMITTED.value: Lifecycle.SUBMITTED,
    ET.ACCEPTED.value: Lifecycle.ACCEPTED,
    ET.ENTRY_POSTED.value: Lifecycle.POSTED,
    ET.IN_CLEARING.value: Lifecycle.IN_CLEARING,
    ET.SETTLED.value: Lifecycle.SETTLED,
    ET.CREDITED.value: Lifecycle.CREDITED,
    ET.AVAILABLE.value: Lifecycle.AVAILABLE,
    ET.RECONCILED.value: Lifecycle.RECONCILED,
    ET.REJECTED.value: Lifecycle.REJECTED,
    ET.FAILED.value: Lifecycle.FAILED,
    ET.RETURNED.value: Lifecycle.RETURNED,
    ET.REVERSED.value: Lifecycle.REVERSED,
    ET.ON_HOLD.value: Lifecycle.ON_HOLD,
}

#: Next evidence needed per state → (min authority, evidence types, gateway verb).
_OUTSTANDING: Dict[Lifecycle, tuple] = {
    Lifecycle.ACCEPTED: (L.CONNECTOR_ACK, ("CONNECTOR_ACK", "PAIN002", "PACS002_STATUS"), "GET_BANK_STATUS"),
    Lifecycle.POSTED: (L.BANK_LEDGER_OBSERVATION, ("API_TRANSACTION_POLL", "CAMT054_NOTIFICATION", "MT940_STATEMENT"), "GET_LEDGER_ENTRY"),
    Lifecycle.SETTLED: (L.CLEARING_SETTLEMENT_CONFIRMATION, ("PACS002_STATUS", "CLEARING_CONFIRMATION"), "GET_SETTLEMENT_STATUS"),
    Lifecycle.CREDITED: (L.DESTINATION_CREDIT_EVIDENCE, ("DESTINATION_CREDIT", "MT910_CREDIT_CONFIRMATION"), "GET_TRANSACTION"),
    Lifecycle.AVAILABLE: (L.DESTINATION_CREDIT_EVIDENCE, ("API_BALANCE_POLL",), "GET_AVAILABLE_BALANCE"),
    Lifecycle.RECONCILED: (L.RECONCILED_FINAL, ("RECONCILIATION_RESULT",), "RUN_RECONCILIATION"),
}


class FinalityState(str, Enum):
    NOT_FINAL = "NOT_FINAL"
    PROVISIONAL = "PROVISIONAL"  # settled by authoritative clearing evidence, not yet credited+reconciled
    FINAL = "FINAL"
    REVERSED = "REVERSED"
    CONFLICTED = "CONFLICTED"


def state_of(event: LedgerEvent) -> Optional[Lifecycle]:
    s = _EVENT_TO_STATE.get(event.event_type)
    # A posted entry on the destination/beneficiary ledger credit side is a credit.
    if s is Lifecycle.POSTED and event.ledger_type in ("BENEFICIARY",) and event.debit_credit_indicator == "C":
        return Lifecycle.CREDITED
    return s


def is_authoritative_for(event: LedgerEvent, state: Lifecycle) -> bool:
    return event.source_authority_level >= int(REQUIRED_AUTHORITY[state])


@dataclass
class Conflict:
    kind: str
    detail: str
    event_ids: List[str]

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "detail": self.detail, "eventIds": self.event_ids}


@dataclass
class LedgerTruthDecision:
    subject: Dict[str, str]
    current_state: str
    observed_state: str
    authoritative_state: str
    authoritative_source: Optional[str]
    authority_level: str
    evidence_set: List[Dict[str, Any]]
    confidence: str
    conflicts: List[Conflict] = field(default_factory=list)
    outstanding_evidence: List[Dict[str, Any]] = field(default_factory=list)
    recommended_action: str = "NONE"
    finality_state: FinalityState = FinalityState.NOT_FINAL
    display_state: str = AWAITING
    awaiting_authoritative_evidence: bool = True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "subject": self.subject,
            "CurrentState": self.current_state,
            "ObservedState": self.observed_state,
            "AuthoritativeState": self.authoritative_state,
            "AuthoritativeSource": self.authoritative_source,
            "AuthorityLevel": self.authority_level,
            "EvidenceSet": self.evidence_set,
            "Confidence": self.confidence,
            "Conflicts": [c.as_dict() for c in self.conflicts],
            "OutstandingEvidence": self.outstanding_evidence,
            "RecommendedAction": self.recommended_action,
            "FinalityState": self.finality_state.value,
            "DisplayState": self.display_state,
            "AwaitingAuthoritativeEvidence": self.awaiting_authoritative_evidence,
        }


def _rank(s: Lifecycle) -> int:
    return _RANK.get(s, -1)


def _detect_conflicts(events: Sequence[LedgerEvent]) -> List[Conflict]:
    out: List[Conflict] = []
    bank = [e for e in events if e.source_authority_level >= L.BANK_LEDGER_OBSERVATION]
    # 1) authoritative rejection vs authoritative progress
    rej = [e for e in bank if state_of(e) in (Lifecycle.REJECTED,)]
    prog = [e for e in bank if (state_of(e) and _rank(state_of(e)) >= _rank(Lifecycle.POSTED))]
    if rej and prog:
        out.append(Conflict("STATUS_CONTRADICTION", "bank-level REJECTED alongside bank-level progress", [e.ledger_event_id for e in rej + prog]))
    # 2) amount / currency disagreement among bank-level movement events of the same direction
    movements: Dict[str, List[LedgerEvent]] = {}
    for e in bank:
        if e.amount and state_of(e) not in (None, Lifecycle.REVERSED, Lifecycle.RETURNED):
            movements.setdefault(e.debit_credit_indicator or "?", []).append(e)
    for dc, evs in movements.items():
        amounts = {(e.currency or "", Decimal(e.amount)) for e in evs}
        currencies = {c for c, _ in amounts}
        if len(currencies) > 1:
            out.append(Conflict("CURRENCY_MISMATCH", f"{dc}: currencies {sorted(currencies)}", [e.ledger_event_id for e in evs]))
        elif len(amounts) > 1:
            out.append(Conflict("AMOUNT_MISMATCH", f"{dc}: amounts {sorted(str(a) for _, a in amounts)}", [e.ledger_event_id for e in evs]))
    return out


def decide(events: Iterable[LedgerEvent], subject: Optional[Dict[str, str]] = None, *, supersession_conflicts: Sequence[str] = ()) -> LedgerTruthDecision:
    evs = sorted({e.ledger_event_id: e for e in events}.values(), key=lambda e: (e.event_timestamp, e.ledger_event_id))
    subject = subject or {}
    if not evs:
        return LedgerTruthDecision(
            subject=subject, current_state=AWAITING, observed_state="UNKNOWN", authoritative_state="UNKNOWN",
            authoritative_source=None, authority_level=L.KORENET_INTENT.name, evidence_set=[], confidence="0.0000",
            recommended_action="REQUEST_EVIDENCE:GET_BANK_STATUS",
        )

    observed: Optional[Lifecycle] = None
    authoritative: Optional[Lifecycle] = None
    auth_event: Optional[LedgerEvent] = None
    negatives: List[tuple] = []
    for e in evs:
        s = state_of(e)
        if s is None:
            continue
        if s in POSITIVE_ORDER:
            if observed is None or _rank(s) > _rank(observed):
                observed = s
            if s is not Lifecycle.RECONCILED and is_authoritative_for(e, s) and (authoritative is None or _rank(s) > _rank(authoritative)):
                authoritative, auth_event = s, e
        else:
            negatives.append((s, e))
    if observed is None and negatives:
        observed = negatives[-1][0]

    # FINAL is derived — never claimed: CREDITED proven + internal reconciliation at level 9
    recon = [e for e in evs if e.evidence_type == EvidenceType.RECONCILIATION_RESULT.value and e.source_authority_level >= L.RECONCILED_FINAL]
    credited = [e for e in evs if state_of(e) is Lifecycle.CREDITED and is_authoritative_for(e, Lifecycle.CREDITED)]
    if credited and recon:
        authoritative, auth_event = Lifecycle.FINAL, recon[-1]

    conflicts = _detect_conflicts(evs)
    for c in supersession_conflicts:
        conflicts.append(Conflict("SUPERSESSION_WITHOUT_AUTHORITY", f"same evidence reference re-issued with different content (prior {c})", [c]))

    auth_negative = [(s, e) for s, e in negatives if is_authoritative_for(e, s)]
    max_level = max(e.source_authority_level for e in evs)
    finality = FinalityState.NOT_FINAL
    current: str

    if any(c.kind != "SUPERSESSION_WITHOUT_AUTHORITY" for c in conflicts) or (conflicts and max_level >= L.BANK_LEDGER_OBSERVATION):
        current, finality = Lifecycle.INVESTIGATION_REQUIRED.value, FinalityState.CONFLICTED
    elif any(s in (Lifecycle.RETURNED, Lifecycle.REVERSED) for s, _ in auth_negative):
        s, e = [x for x in auth_negative if x[0] in (Lifecycle.RETURNED, Lifecycle.REVERSED)][-1]
        current, finality, auth_event = s.value, FinalityState.REVERSED, e
    elif any(s is Lifecycle.REJECTED for s, _ in auth_negative) and (authoritative is None or _rank(authoritative) < _rank(Lifecycle.POSTED)):
        s, e = [x for x in auth_negative if x[0] is Lifecycle.REJECTED][-1]
        current, auth_event = s.value, e
    elif any(s is Lifecycle.FAILED for s, _ in auth_negative) and (authoritative is None or _rank(authoritative) < _rank(Lifecycle.ACCEPTED)):
        current = Lifecycle.FAILED.value
    elif any(s is Lifecycle.ON_HOLD for s, _ in auth_negative):
        current = Lifecycle.ON_HOLD.value
    else:
        current = authoritative.value if authoritative else AWAITING

    if finality not in (FinalityState.CONFLICTED, FinalityState.REVERSED) and authoritative is not None:
        if authoritative is Lifecycle.FINAL:
            finality = FinalityState.FINAL
        elif _rank(authoritative) >= _rank(Lifecycle.SETTLED):
            finality = FinalityState.PROVISIONAL

    awaiting = max_level < L.BANK_LEDGER_OBSERVATION
    observed_v = observed.value if observed else "UNKNOWN"
    authoritative_v = authoritative.value if authoritative else "UNKNOWN"

    # outstanding evidence: every positive state above the authoritative one up to RECONCILED
    outstanding = []
    if finality not in (FinalityState.CONFLICTED, FinalityState.REVERSED, FinalityState.FINAL) and current not in (
        Lifecycle.REJECTED.value, Lifecycle.FAILED.value
    ):
        start = _rank(authoritative) + 1 if authoritative else 0
        for s in POSITIVE_ORDER[start:]:
            if s in _OUTSTANDING:
                lvl, types, verb = _OUTSTANDING[s]
                outstanding.append({"state": s.value, "minimumAuthority": lvl.name, "acceptableEvidence": list(types), "requestVerb": verb})

    if finality is FinalityState.CONFLICTED:
        action = "OPEN_INVESTIGATION"
    elif current == Lifecycle.ON_HOLD.value:
        action = "REVIEW_HOLD"
    elif outstanding:
        action = f"REQUEST_EVIDENCE:{outstanding[0]['requestVerb']}"
    else:
        action = "NONE"

    # confidence: authority fraction, corroboration bonus, conflict penalty — deterministic
    top = auth_event.source_authority_level if auth_event else max_level
    corroborating = {e.source_system for e in evs if e.source_authority_level >= top}
    conf = Decimal(top) / Decimal(9) + Decimal("0.02") * (len(corroborating) - 1)
    if conflicts:
        conf = conf / 2
    conf = min(conf, Decimal(1))

    # §18 display: guarded states only when authoritative; divergence is labelled
    if finality is FinalityState.CONFLICTED:
        display = Lifecycle.INVESTIGATION_REQUIRED.value
    elif current == AWAITING and observed is not None and observed in POSITIVE_ORDER:
        display = PENDING_EXTERNAL if observed in GUARDED_STATES or _rank(observed) > _rank(Lifecycle.SUBMITTED) else observed.value
    elif observed is not None and authoritative is not None and observed in POSITIVE_ORDER and _rank(observed) > _rank(authoritative):
        display = f"{authoritative.value} · {PENDING_EXTERNAL}"
    else:
        display = current

    return LedgerTruthDecision(
        subject=subject,
        current_state=current,
        observed_state=observed_v,
        authoritative_state=authoritative_v,
        authoritative_source=(auth_event.source_system if auth_event else None),
        authority_level=AuthorityLevel(top).name,
        evidence_set=[
            {
                "ledgerEventId": e.ledger_event_id,
                "eventType": e.event_type,
                "evidenceType": e.evidence_type,
                "sourceSystem": e.source_system,
                "authority": AuthorityLevel(e.source_authority_level).name,
                "claimedAuthority": AuthorityLevel(e.claimed_authority_level).name,
                "authorityBasis": e.authority_basis,
                "eventTimestamp": e.event_timestamp,
            }
            for e in evs
        ],
        confidence=format(conf, ".4f"),
        conflicts=conflicts,
        outstanding_evidence=outstanding,
        recommended_action=action,
        finality_state=finality,
        display_state=display,
        awaiting_authoritative_evidence=awaiting,
    )


def may_display(state: str, decision: LedgerTruthDecision) -> bool:
    """§18 guard for any consumer (Arena, Universal Settlement)."""
    try:
        s = Lifecycle(state)
    except ValueError:
        return True
    if s not in GUARDED_STATES:
        return True
    if decision.authoritative_state == "UNKNOWN":
        return False
    a = Lifecycle(decision.authoritative_state)
    return a in POSITIVE_ORDER and _rank(a) >= _rank(s)


def finality_permitted(decision: LedgerTruthDecision) -> bool:
    """§19 — Universal Settlement must consume this before declaring finality."""
    return decision.finality_state is FinalityState.FINAL and not decision.conflicts
