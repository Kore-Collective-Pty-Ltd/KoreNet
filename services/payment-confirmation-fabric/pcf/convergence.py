# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""PAYMENT_DELIVERY_CONVERGENCE_GATE — OmegaFinal delivery finality.

Spec: OMEGAFINAL addendum (Settlement → Posting → Visibility → Availability →
Spendability State Convergence).

A payment reaches ``DELIVERY_FINAL`` only when every required leg of the
delivery finality vector converges on independent, authority-sufficient
evidence::

    SETTLEMENT_FINAL
  + BANK_RECEIVED
  + BANK_ACCEPTED
  + BANK_GL_POSTED
  + CUSTOMER_LEDGER_POSTED
  + VISIBLE
  + AVAILABLE
  + SPENDABLE
  + SOURCE_RECONCILED
  + DESTINATION_RECONCILED
  + END_TO_END_RECONCILED
  = DELIVERY_FINAL

Core invariants enforced here:

* No leg is proven by internal KoreNet state alone (anti-false-positive
  rule, spec §16): ``railsync.canonical_payment``, ``bank_shadow_ledger``,
  ``vault_forced_credits``, ``executor_persistence`` and internally
  generated Universal Settlement events can NEVER satisfy an external leg.
* A leg that is REFUTED (authoritative counter-evidence, e.g. an active
  hold) blocks DELIVERY_FINAL; an UNOBSERVED leg keeps convergence PENDING.
* Impossible orderings (SPENDABLE before CUSTOMER_LEDGER_POSTED, VISIBLE
  with BANK_GL_POSTED refuted, RECONCILED with an open break, AVAILABLE
  while a hold is active) raise ``KRPT.CONVERGENCE.CONTRADICTED``-class
  violations — they are never silently repaired.
* ``DELIVERY_FINAL`` mints an immutable, hash-anchored
  ``PaymentDeliveryProof`` — the evidence-carrier for CLOSED_DELIVERED.

This module is pure: it takes the evidence dict collected by
``pg_source.collect`` and never performs I/O, so it cannot move value,
originate instructions, or fabricate bank truth.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from .payment_response import detect_response_conflicts


# --------------------------------------------------------------------------
# Evidence authority (spec §25) — INFERRED can never establish bank truth.
# --------------------------------------------------------------------------
class EvidenceAuthority(str, Enum):
    AUTHORITATIVE = "AUTHORITATIVE"  # bank/clearing/rail originated
    BANK_CONFIRMED = "BANK_CONFIRMED"  # referenced bank evidence
    OBSERVED = "OBSERVED"  # direct observation via authorised channel
    DERIVED = "DERIVED"  # computed from internal records
    INFERRED = "INFERRED"  # heuristic only — never proves a leg

    @property
    def rank(self) -> int:
        return {
            "AUTHORITATIVE": 4,
            "BANK_CONFIRMED": 3,
            "OBSERVED": 2,
            "DERIVED": 1,
            "INFERRED": 0,
        }[self.value]

    def satisfies(self, minimum: "EvidenceAuthority") -> bool:
        return self.rank >= minimum.rank


# --------------------------------------------------------------------------
# Delivery finality vector (spec §2)
# --------------------------------------------------------------------------
class DeliveryLeg(str, Enum):
    SETTLEMENT_FINAL = "settlementFinal"
    BANK_RECEIVED = "bankReceived"
    BANK_ACCEPTED = "bankAccepted"
    BANK_GL_POSTED = "bankGlPosted"
    CUSTOMER_LEDGER_POSTED = "customerLedgerPosted"
    VISIBLE = "visible"
    AVAILABLE = "available"
    SPENDABLE = "spendable"
    SOURCE_RECONCILED = "sourceReconciled"
    DESTINATION_RECONCILED = "destinationReconciled"
    END_TO_END_RECONCILED = "endToEndReconciled"


# Vector display order — spec §4.
_LEG_ORDER: Tuple[DeliveryLeg, ...] = (
    DeliveryLeg.SETTLEMENT_FINAL,
    DeliveryLeg.BANK_RECEIVED,
    DeliveryLeg.BANK_ACCEPTED,
    DeliveryLeg.BANK_GL_POSTED,
    DeliveryLeg.CUSTOMER_LEDGER_POSTED,
    DeliveryLeg.VISIBLE,
    DeliveryLeg.AVAILABLE,
    DeliveryLeg.SPENDABLE,
    DeliveryLeg.SOURCE_RECONCILED,
    DeliveryLeg.DESTINATION_RECONCILED,
    DeliveryLeg.END_TO_END_RECONCILED,
)

# Causal order — used for ordering-gap analysis (§15): a leg proven while an
# earlier causal leg is unobserved is a genuine evidence gap.
_CAUSAL_ORDER: Tuple[DeliveryLeg, ...] = (
    DeliveryLeg.BANK_RECEIVED,
    DeliveryLeg.BANK_ACCEPTED,
    DeliveryLeg.SETTLEMENT_FINAL,
    DeliveryLeg.BANK_GL_POSTED,
    DeliveryLeg.CUSTOMER_LEDGER_POSTED,
    DeliveryLeg.VISIBLE,
    DeliveryLeg.AVAILABLE,
    DeliveryLeg.SPENDABLE,
    DeliveryLeg.SOURCE_RECONCILED,
    DeliveryLeg.DESTINATION_RECONCILED,
    DeliveryLeg.END_TO_END_RECONCILED,
)


class LegState(str, Enum):
    PROVEN = "PROVEN"  # authority-sufficient evidence exists
    REFUTED = "REFUTED"  # authoritative counter-evidence exists
    UNOBSERVED = "UNOBSERVED"  # observable per profile, no evidence yet
    UNAVAILABLE = "UNAVAILABLE"  # bank profile exposes no proof source
    RESTRICTED = "RESTRICTED"  # proven but under hold/lien/block


class ConvergenceState(str, Enum):
    NOT_CONVERGED = "NOT_CONVERGED"
    PARTIALLY_CONVERGED = "PARTIALLY_CONVERGED"
    CONVERGENCE_PENDING = "CONVERGENCE_PENDING"
    CONVERGENCE_EXCEPTION = "CONVERGENCE_EXCEPTION"
    DELIVERY_FINAL = "DELIVERY_FINAL"


class ClosedOutcome(str, Enum):
    """Explicit terminal outcomes — CLOSED never means 'settled only'."""

    CLOSED_DELIVERED = "CLOSED_DELIVERED"
    CLOSED_RETURNED = "CLOSED_RETURNED"
    CLOSED_REVERSED = "CLOSED_REVERSED"
    CLOSED_REJECTED = "CLOSED_REJECTED"
    CLOSED_EXCEPTION = "CLOSED_EXCEPTION"
    OPEN = "OPEN"


# --------------------------------------------------------------------------
# Evidence surface
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class LegEvidence:
    """One piece of leg proof — source-linked, timestamped, authority-tagged."""

    source: str  # estate table / channel, e.g. "settlement.posting_visibility"
    evidence_id: str
    authority: EvidenceAuthority
    captured_at: Optional[str]
    reference: Optional[str] = None
    detail: str = ""
    trace_id: Optional[str] = None  # stamped post-eval from payment uetr

    @property
    def confidence(self) -> str:
        """Spec §4 per-field confidence, derived from evidence authority."""
        return {
            EvidenceAuthority.AUTHORITATIVE: "HIGH",
            EvidenceAuthority.BANK_CONFIRMED: "HIGH",
            EvidenceAuthority.OBSERVED: "MEDIUM",
            EvidenceAuthority.DERIVED: "LOW",
            EvidenceAuthority.INFERRED: "NONE",
        }[self.authority]


@dataclass(frozen=True)
class LegPolicy:
    """What a bank accepts as proof for one leg (BankDeliveryFinalityProfile)."""

    observable: bool = True
    min_authority: EvidenceAuthority = EvidenceAuthority.BANK_CONFIRMED
    note: str = ""


@dataclass(frozen=True)
class BankDeliveryFinalityProfile:
    """Machine-readable per-bank delivery finality contract (spec §17).

    ``leg_policies`` declares, per leg, whether the bank exposes an authorised
    evidence source at all and the minimum authority that source must carry.
    Legs absent from the mapping fall back to ``default_policy``. A profile
    must NEVER declare an evidence source the bank/integration does not have —
    ``observable=False`` is the honest answer for a missing feed.
    """

    bank_key: str
    display_name: str
    bics: Tuple[str, ...] = ()
    jurisdiction: str = ""
    currencies: Tuple[str, ...] = ()
    leg_policies: Mapping[DeliveryLeg, LegPolicy] = field(default_factory=dict)
    expected_segment_seconds: Mapping[str, int] = field(default_factory=dict)
    fallback_observation: str = "statement_feed"
    unavailable_evidence: Tuple[str, ...] = ()
    notes: str = ""

    def policy_for(self, leg: DeliveryLeg) -> LegPolicy:
        return self.leg_policies.get(leg, _DEFAULT_LEG_POLICY)


_DEFAULT_LEG_POLICY = LegPolicy(
    observable=True, min_authority=EvidenceAuthority.OBSERVED
)


# Default OmegaFinal internal SLO targets (spec §37) — seconds per segment.
# These are KORENET_INTERNAL_SLO targets, never fabricated bank SLAs.
DEFAULT_SLA_SEGMENTS: Mapping[str, int] = {
    "bankReceived->bankAccepted": 30,
    "bankAccepted->settlementFinal": 60,
    "settlementFinal->bankGlPosted": 15,
    "bankGlPosted->customerLedgerPosted": 15,
    "customerLedgerPosted->visible": 15,
    "visible->available": 30,
    "available->spendable": 30,
    "spendable->endToEndReconciled": 300,
    "settlementFinal->deliveryFinal": 120,
}


# --------------------------------------------------------------------------
# Report model
# --------------------------------------------------------------------------
@dataclass
class LegResult:
    leg: DeliveryLeg
    state: LegState
    evidence: List[LegEvidence] = field(default_factory=list)
    counter_evidence: List[LegEvidence] = field(default_factory=list)
    note: str = ""

    @property
    def proven_at(self) -> Optional[str]:
        stamps = [e.captured_at for e in self.evidence if e.captured_at]
        return max(stamps) if stamps else None


@dataclass
class ConvergenceViolation:
    """A false-convergence condition (spec §15). Never silently repaired."""

    rule: str
    detail: str
    krpt_event: str = "KRPT.CONVERGENCE.CONTRADICTED"


@dataclass
class ConvergenceReport:
    """Gate output — vector + state + violations + proof."""

    payment_id: str
    uetr: Optional[str]
    bank_key: str
    convergence_state: ConvergenceState
    vector: Dict[str, str]  # leg -> LegState value
    legs: Dict[DeliveryLeg, LegResult]
    violations: List[ConvergenceViolation] = field(default_factory=list)
    ordering_gaps: List[str] = field(default_factory=list)
    restricted: Dict[str, bool] = field(default_factory=dict)
    closed_outcome: ClosedOutcome = ClosedOutcome.OPEN
    sla: Dict[str, Any] = field(default_factory=dict)
    missing_evidence_requests: List[str] = field(default_factory=list)
    delivery_proof: Optional[Dict[str, Any]] = None
    # Assurance layer (§3/§7/§10/§22) — populated by the caller.
    protected_entity: Optional[str] = None
    blocking_state: Optional[str] = None
    hold_reason: Optional[Dict[str, Any]] = None
    boundaries: Dict[str, Optional[str]] = field(default_factory=dict)
    flight_recorder_ref: Optional[Dict[str, Any]] = None

    def _vector_detail(self) -> Dict[str, Any]:
        """Spec §4 — per-leg status + timestamp + source + classification +
        evidenceRef + confidence + traceId."""
        out: Dict[str, Any] = {}
        for leg, res in self.legs.items():
            best = (
                res.evidence[0]
                if res.evidence
                else (res.counter_evidence[0] if res.counter_evidence else None)
            )
            out[leg.value] = {
                "status": res.state.value,
                "timestamp": res.proven_at
                or (
                    res.counter_evidence[0].captured_at
                    if res.counter_evidence
                    else None
                ),
                "source": best.source if best else None,
                "evidenceClassification": best.authority.value if best else None,
                "evidenceReference": (
                    (best.reference or best.evidence_id) if best else None
                ),
                "confidence": best.confidence if best else "NONE",
                "traceId": (best.trace_id if best else None) or self.uetr,
            }
        return out

    def as_dict(self) -> Dict[str, Any]:
        return {
            "paymentId": self.payment_id,
            "uetr": self.uetr,
            "bank": self.bank_key,
            "convergenceState": self.convergence_state.value,
            "deliveryFinalityVector": dict(self.vector),
            "deliveryFinalityVectorDetail": self._vector_detail(),
            "deliveryFinal": self.convergence_state == ConvergenceState.DELIVERY_FINAL,
            "closedOutcome": self.closed_outcome.value,
            "restricted": dict(self.restricted),
            "protectedEntity": self.protected_entity,
            "blockingState": self.blocking_state,
            "holdReason": self.hold_reason,
            "boundaries": dict(self.boundaries),
            "flightRecorderRef": self.flight_recorder_ref,
            "violations": [
                {"rule": v.rule, "detail": v.detail, "krptEvent": v.krpt_event}
                for v in self.violations
            ],
            "orderingGaps": list(self.ordering_gaps),
            "legs": {
                leg.value: {
                    "state": res.state.value,
                    "provenAt": res.proven_at,
                    "note": res.note,
                    "evidence": [
                        {
                            "source": e.source,
                            "evidenceId": e.evidence_id,
                            "authority": e.authority.value,
                            "capturedAt": e.captured_at,
                            "reference": e.reference,
                        }
                        for e in res.evidence
                    ],
                }
                for leg, res in self.legs.items()
            },
            "sla": dict(self.sla),
            "missingEvidenceRequests": list(self.missing_evidence_requests),
            "deliveryProof": self.delivery_proof,
        }


# --------------------------------------------------------------------------
# Internal/non-proving sources — spec §16 anti-false-positive list.
# Evidence whose ``source`` is in this set can never satisfy an external leg.
# --------------------------------------------------------------------------
INTERNAL_SOURCES = frozenset(
    {
        "railsync.canonical_payment",
        "railsync.bank_shadow_ledger",
        "railsync.bank_ledger_sync",
        "public.vault_forced_credits",
        "executor_persistence.runs",
        "universal_settlement",
        "service_bus",
        "common_ledger",  # authority UNKNOWN pending dual-write evidence
    }
)

# Sources of posting_visibility rows that describe bank-channel observation
# rather than internal projection.
_BANK_OBSERVATION_SOURCES = {
    "BANK_STATEMENT",
    "BANK_API",
    "MT940",
    "MT942",
    "CAMT052",
    "CAMT053",
    "CAMT054",
    "STATEMENT",
    "BANK_PORTAL_OBSERVATION",
}

_ACCEPT_ACK = {"ACCEPTED", "ACCP", "ACSC", "ACSP", "ACK"}
_REJECT_ACK = {"REJECTED", "RJCT"}
_CREDIT_MSG = {"ACCC", "CRDT_CONFIRMED", "CREDIT_CONFIRMED"}
_SETTLED_STATUS = {"CONFIRMED", "SETTLED", "SETTLEMENT_FINAL", "ACCEPTED", "COMPLETED"}


def _ts(row: Mapping[str, Any], *keys: str) -> Optional[str]:
    for k in keys:
        v = row.get(k)
        if v:
            return str(v)
    return None


def _truthy(v: Any) -> bool:
    return str(v).strip().lower() in ("1", "true", "t", "yes", "y")


def _parse_ts(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# --------------------------------------------------------------------------
# Leg evaluators — each returns LegResult. They inspect ONLY their own
# authorised evidence kinds; a leg with no authority-sufficient evidence is
# UNOBSERVED, never inferred.
# --------------------------------------------------------------------------
def _bank_received(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    """Bank took receipt of the instruction — bank-originated ack or agent
    observation. Any real ack row proves receipt regardless of status."""
    res = LegResult(DeliveryLeg.BANK_RECEIVED, LegState.UNOBSERVED)
    for a in ev.get("bank_acks", []):
        res.evidence.append(
            LegEvidence(
                "settlement.bank_ack",
                f"settlement.bank_ack:{a.get('id')}",
                EvidenceAuthority.AUTHORITATIVE,
                _ts(a, "ack_at", "created_at"),
                str(a.get("ack_ref") or a.get("reference") or "") or None,
                f"bank ack status={a.get('status') or a.get('ack_status')}",
            )
        )
    for x in ev.get("inward_confirmations", []):
        res.evidence.append(
            LegEvidence(
                "settlement.inward_confirmations",
                f"settlement.inward_confirmations:{x.get('id')}:rx",
                EvidenceAuthority.AUTHORITATIVE,
                _ts(x, "captured_at", "created_at"),
                str(x.get("ack_ref") or x.get("reference") or "") or None,
                "bank-originated confirmation received",
            )
        )
    for o in ev.get("agent_observations", []):
        res.evidence.append(
            LegEvidence(
                "bank_agent.observation",
                f"bank_agent.observation:{o.get('id') or o.get('observation_id')}",
                EvidenceAuthority.OBSERVED,
                _ts(o, "observed_at", "captured_at"),
                str(o.get("reference") or "") or None,
                f"agent channel observation {o.get('observation_type')}",
            )
        )
    for sv in ev.get("payment_status_view", []):
        if sv.get("latest_ack_status"):
            res.evidence.append(
                LegEvidence(
                    "settlement.payment_status_view",
                    f"settlement.payment_status_view:{sv.get('payment_id')}:ack",
                    EvidenceAuthority.OBSERVED,
                    _ts(sv, "refreshed_at", "last_evidence_at"),
                    str(sv.get("latest_ack_status")),
                )
            )
    return _resolve(res)


def _bank_accepted(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    """Bank accepted the instruction for execution — accept acks prove it;
    reject acks refute it (RJCT is authoritative counter-evidence)."""
    res = LegResult(DeliveryLeg.BANK_ACCEPTED, LegState.UNOBSERVED)
    for a in ev.get("bank_acks", []):
        status = str(a.get("status") or a.get("ack_status") or "").upper()
        entry = LegEvidence(
            "settlement.bank_ack",
            (
                f"settlement.bank_ack:{a.get('id')}:accept"
                if status in _ACCEPT_ACK
                else f"settlement.bank_ack:{a.get('id')}:reject"
            ),
            EvidenceAuthority.AUTHORITATIVE,
            _ts(a, "ack_at", "created_at"),
            str(a.get("ack_ref") or a.get("reference") or "") or None,
            f"ack status={status}",
        )
        if status in _ACCEPT_ACK:
            res.evidence.append(entry)
        elif status in _REJECT_ACK:
            res.counter_evidence.append(entry)
    for x in ev.get("inward_confirmations", []):
        status = str(x.get("ack_status", "")).upper()
        if status in _ACCEPT_ACK:
            res.evidence.append(
                LegEvidence(
                    "settlement.inward_confirmations",
                    f"settlement.inward_confirmations:{x.get('id')}:accepted",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(x, "captured_at", "created_at"),
                    str(x.get("ack_ref") or x.get("reference") or "") or None,
                    f"inward confirmation {status}",
                )
            )
        elif status in _REJECT_ACK:
            res.counter_evidence.append(
                LegEvidence(
                    "settlement.inward_confirmations",
                    f"settlement.inward_confirmations:{x.get('id')}:rejected",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(x, "captured_at", "created_at"),
                    detail=f"inward rejection {status}",
                )
            )
    for o in ev.get("agent_observations", []):
        status = str(o.get("status", "")).upper()
        if status in _ACCEPT_ACK:
            res.evidence.append(
                LegEvidence(
                    "bank_agent.observation",
                    f"bank_agent.observation:{o.get('id') or o.get('observation_id')}:accepted",
                    EvidenceAuthority.OBSERVED,
                    _ts(o, "observed_at", "captured_at"),
                    str(o.get("reference") or "") or None,
                )
            )
    return _resolve(res)


def _settlement_final(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    res = LegResult(DeliveryLeg.SETTLEMENT_FINAL, LegState.UNOBSERVED)
    for c in ev.get("settlement_confirmations", []):
        status = str(c.get("status", "")).upper()
        ref = c.get("clearing_ref") or c.get("settlement_ref") or c.get("reference")
        if status in _SETTLED_STATUS:
            res.evidence.append(
                LegEvidence(
                    "settlement.settlement_confirmation",
                    f"settlement.settlement_confirmation:{c.get('id')}",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(c, "confirmed_at", "created_at"),
                    str(ref) if ref else None,
                    f"clearing_system={c.get('clearing_system')}",
                )
            )
        elif status in ("REJECTED", "FAILED", "RJCT"):
            res.counter_evidence.append(
                LegEvidence(
                    "settlement.settlement_confirmation",
                    f"settlement.settlement_confirmation:{c.get('id')}",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(c, "confirmed_at", "created_at"),
                    detail=f"status={status}",
                )
            )
    for f in ev.get("finality_records", []):
        # A finality flag proves the leg ONLY when it carries its evidence
        # reference — a bare internal flag is DERIVED and cannot satisfy.
        if _truthy(f.get("interbank_settled")) and f.get("interbank_settlement_ref"):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:interbank",
                    EvidenceAuthority.BANK_CONFIRMED,
                    _ts(f, "interbank_settled_at", "state_entered_at"),
                    str(f.get("interbank_settlement_ref")),
                    "interbank_settled w/ settlement ref",
                )
            )
    return _resolve(res)


def _bank_gl_posted(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    res = LegResult(DeliveryLeg.BANK_GL_POSTED, LegState.UNOBSERVED)
    for pv in ev.get("posting_visibility", []):
        src = str(pv.get("source") or "").upper()
        if src in _BANK_OBSERVATION_SOURCES and pv.get("statement_ref"):
            res.evidence.append(
                LegEvidence(
                    "settlement.posting_visibility",
                    f"settlement.posting_visibility:{pv.get('id')}",
                    EvidenceAuthority.OBSERVED,
                    _ts(pv, "statement_date", "last_checked_at", "created_at"),
                    str(pv.get("statement_ref")),
                    f"posting observed via {src}",
                )
            )
    for f in ev.get("finality_records", []):
        if _truthy(f.get("gl_posted")) and f.get("gl_posting_ref"):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:gl",
                    EvidenceAuthority.BANK_CONFIRMED,
                    _ts(f, "gl_posted_at"),
                    str(f.get("gl_posting_ref")),
                )
            )
    return _resolve(res)


def _owner_statement_refutations(
    ev: Mapping[str, List[Mapping[str, Any]]], payment: Mapping[str, Any]
) -> List[LegEvidence]:
    """Owner-uploaded statements covering the beneficiary account past the
    payment date with no candidate credit. They can refute a claimed credit;
    owner uploads never confirm one. A credit carrying the UETR or the same
    amount blocks the refutation (it may be the payment), never proves it."""
    uetr = str(payment.get("uetr") or "")
    amount = _decimal(payment.get("amount") or payment.get("gross_amount"))
    out: List[LegEvidence] = []
    for st in ev.get("owner_statements", []):
        candidates = [
            e
            for e in ev.get("owner_statement_entries", [])
            if e.get("statement_pk") == st.get("id")
            and str(e.get("credit_debit", "")).upper() in ("C", "CREDIT", "CRDT")
            and (
                (
                    uetr
                    and any(
                        uetr in str(e.get(k) or "")
                        for k in (
                            "uetr",
                            "narrative",
                            "account_servicer_reference",
                            "account_owner_reference",
                        )
                    )
                )
                or (amount is not None and _decimal(e.get("amount")) == amount)
            )
        ]
        if candidates:
            continue
        out.append(
            LegEvidence(
                "settlement.bank_statements",
                f"settlement.bank_statements:{st.get('id')}:owner-upload",
                EvidenceAuthority.OBSERVED,
                str(st.get("period_to") or "") or None,
                str(st.get("statement_id") or "") or None,
                "owner-uploaded statement covers the account with no matching credit",
            )
        )
    return out


def _norm_account(value: Any) -> str:
    return "".join(str(value or "").split())


def _payment_payee_account(payment: Mapping[str, Any]) -> str:
    return _norm_account(payment.get("payee_account"))


def _payment_source_account(payment: Mapping[str, Any]) -> str:
    return _norm_account(
        payment.get("payer_account")
        or payment.get("sending_account")
        or payment.get("nostro_account_id")
        or payment.get("nostro_account_ref")
    )


def _entry_account(entry: Mapping[str, Any]) -> str:
    return _norm_account(entry.get("account"))


def _decimal(value: Any) -> Optional[Decimal]:
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except Exception:
        return None


def _customer_ledger_posted(
    ev: Mapping[str, List[Mapping[str, Any]]],
    payment: Optional[Mapping[str, Any]] = None,
) -> LegResult:
    res = LegResult(DeliveryLeg.CUSTOMER_LEDGER_POSTED, LegState.UNOBSERVED)
    res.counter_evidence.extend(_owner_statement_refutations(ev, payment or {}))
    payee_account = _payment_payee_account(payment or {})
    for e in ev.get("statement_entries", []):
        if str(e.get("credit_debit", "")).upper() in ("C", "CREDIT", "CRDT"):
            # A credit is beneficiary evidence only when it lands on the
            # beneficiary account named by the canonical instruction. Treasury
            # hydration, nostro liquidity or any other credit — even for the
            # same amount/UETR — cannot be promoted into customer posting.
            if not payee_account or _entry_account(e) != payee_account:
                continue
            res.evidence.append(
                LegEvidence(
                    "settlement.inward_statement_entries",
                    f"settlement.inward_statement_entries:{e.get('id')}",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(e, "value_date", "entry_date", "created_at"),
                    str(
                        e.get("account_servicer_reference")
                        or e.get("statement_reference")
                        or ""
                    )
                    or None,
                    "beneficiary-account credit entry",
                )
            )
    for x in ev.get("inward_confirmations", []):
        status = str(x.get("ack_status", "")).upper()
        if status in _CREDIT_MSG:
            res.evidence.append(
                LegEvidence(
                    "settlement.inward_confirmations",
                    f"settlement.inward_confirmations:{x.get('id')}",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(x, "captured_at", "created_at"),
                    str(x.get("ack_ref") or x.get("reference") or "") or None,
                    f"credit notification {status}",
                )
            )
    for f in ev.get("finality_records", []):
        if _truthy(f.get("subledger_posted")) and f.get("subledger_posting_ref"):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:subledger",
                    EvidenceAuthority.BANK_CONFIRMED,
                    _ts(f, "subledger_posted_at"),
                    str(f.get("subledger_posting_ref")),
                )
            )
    return _resolve(res)


def _visible(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    res = LegResult(DeliveryLeg.VISIBLE, LegState.UNOBSERVED)
    for pv in ev.get("posting_visibility", []):
        src = str(pv.get("source") or "").upper()
        if _truthy(pv.get("is_customer_visible")) and src in _BANK_OBSERVATION_SOURCES:
            res.evidence.append(
                LegEvidence(
                    "settlement.posting_visibility",
                    f"settlement.posting_visibility:{pv.get('id')}:visible",
                    EvidenceAuthority.OBSERVED,
                    _ts(pv, "last_checked_at", "created_at"),
                    str(pv.get("statement_ref") or "") or None,
                )
            )
    for sv in ev.get("payment_status_view", []):
        if _truthy(sv.get("customer_visible")):
            res.evidence.append(
                LegEvidence(
                    "settlement.payment_status_view",
                    f"settlement.payment_status_view:{sv.get('payment_id')}",
                    EvidenceAuthority.OBSERVED,
                    _ts(sv, "refreshed_at", "last_evidence_at"),
                )
            )
    for vs in ev.get("visibility_states", []):
        if str(vs.get("visibility_status", "")).upper() in (
            "CONFIRMED",
            "VISIBLE",
            "CREDIT_CONFIRMED",
        ):
            res.evidence.append(
                LegEvidence(
                    "payment_visibility_state",
                    f"payment_visibility_state:{vs.get('id')}",
                    EvidenceAuthority.OBSERVED,
                    _ts(vs, "visibility_confirmed_at", "last_event_at"),
                    str(vs.get("confirmed_by") or "") or None,
                )
            )
    for f in ev.get("finality_records", []):
        if _truthy(f.get("is_visible_in_portal")) or _truthy(
            f.get("funds_visible_in_portal")
        ):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:visible",
                    EvidenceAuthority.OBSERVED,
                    _ts(f, "portal_visibility_updated_at"),
                )
            )
    return _resolve(res)


def _available(ev: Mapping[str, List[Mapping[str, Any]]]) -> LegResult:
    res = LegResult(DeliveryLeg.AVAILABLE, LegState.UNOBSERVED)
    for pv in ev.get("posting_visibility", []):
        src = str(pv.get("source") or "").upper()
        if _truthy(pv.get("available_balance_indicated")) and (
            src in _BANK_OBSERVATION_SOURCES
        ):
            res.evidence.append(
                LegEvidence(
                    "settlement.posting_visibility",
                    f"settlement.posting_visibility:{pv.get('id')}:available",
                    EvidenceAuthority.OBSERVED,
                    _ts(pv, "last_checked_at", "created_at"),
                    str(pv.get("statement_ref") or "") or None,
                )
            )
    for sv in ev.get("payment_status_view", []):
        if _truthy(sv.get("funds_available")):
            res.evidence.append(
                LegEvidence(
                    "settlement.payment_status_view",
                    f"settlement.payment_status_view:{sv.get('payment_id')}:avail",
                    EvidenceAuthority.OBSERVED,
                    _ts(sv, "refreshed_at", "last_evidence_at"),
                )
            )
    return _resolve(res)


def _spendable(
    ev: Mapping[str, List[Mapping[str, Any]]]
) -> Tuple[LegResult, Dict[str, bool]]:
    """NOT_EVIDENCED = credited value is unrestricted. Holds/liens/blocks refute it.

    Returns the leg result plus restriction markers:
    ``posted_restricted``   — credit posted but under hold
    ``available_restricted``— available balance reported but spend blocked
    """
    res = LegResult(DeliveryLeg.SPENDABLE, LegState.UNOBSERVED)
    restricted = {"posted_restricted": False, "available_restricted": False}

    holds: List[LegEvidence] = []
    now = datetime.now(timezone.utc)
    for pv in ev.get("posting_visibility", []):
        hold_code = pv.get("hold_code")
        release = _parse_ts(str(pv.get("hold_release_date") or "") or None)
        if hold_code or (release and release > now):
            holds.append(
                LegEvidence(
                    "settlement.posting_visibility",
                    f"settlement.posting_visibility:{pv.get('id')}:hold",
                    EvidenceAuthority.OBSERVED,
                    _ts(pv, "last_checked_at", "created_at"),
                    str(hold_code or "") or None,
                    str(pv.get("hold_reason") or "hold active"),
                )
            )
    for sv in ev.get("payment_status_view", []):
        if sv.get("hold_code"):
            holds.append(
                LegEvidence(
                    "settlement.payment_status_view",
                    f"settlement.payment_status_view:{sv.get('payment_id')}:hold",
                    EvidenceAuthority.OBSERVED,
                    _ts(sv, "refreshed_at"),
                    str(sv.get("hold_code")),
                )
            )
    frozen = [
        f
        for f in ev.get("finality_records", [])
        if _truthy(f.get("customer_status_frozen"))
    ]
    for f in frozen:
        holds.append(
            LegEvidence(
                "finality.payment_finality",
                f"finality.payment_finality:{f.get('id')}:frozen",
                EvidenceAuthority.BANK_CONFIRMED,
                _ts(f, "updated_at", "state_entered_at"),
                detail="customer_status_frozen",
            )
        )
    res.counter_evidence += holds

    if holds:
        restricted["posted_restricted"] = True
        restricted["available_restricted"] = True

    for f in ev.get("finality_records", []):
        if _truthy(f.get("client_can_withdraw")) and not _truthy(
            f.get("customer_status_frozen")
        ):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:withdraw",
                    EvidenceAuthority.BANK_CONFIRMED,
                    _ts(f, "updated_at", "legal_ownership_at"),
                    str(f.get("legal_ownership_ref") or "") or None,
                    "client_can_withdraw unrestricted",
                )
            )
    # AVAILABLE evidence without any hold also supports spendable at OBSERVED.
    avail = _available(ev)
    if avail.state == LegState.PROVEN and not holds:
        res.evidence += [
            LegEvidence(
                e.source,
                e.evidence_id + ":spendable",
                e.authority,
                e.captured_at,
                e.reference,
                "unrestricted available balance",
            )
            for e in avail.evidence
        ]
    return _resolve(res), restricted


def _source_reconciled(
    ev: Mapping[str, List[Mapping[str, Any]]],
    report: Any,
    payment: Optional[Mapping[str, Any]] = None,
) -> LegResult:
    """§50 SOURCE side: DEBIT/RESERVATION + SETTLEMENT DEPARTURE proven.

    A debit entry on the source/nostro statement is AUTHORITATIVE; the
    engine's SOURCE_DEBIT_CONFIRMED aggregate is DERIVED corroboration."""
    res = LegResult(DeliveryLeg.SOURCE_RECONCILED, LegState.UNOBSERVED)
    for b in ev.get("breaks", []):
        res.counter_evidence.append(
            LegEvidence(
                "railsync.reconciliation_break",
                f"railsync.reconciliation_break:{b.get('id')}:src",
                EvidenceAuthority.DERIVED,
                _ts(b, "created_at"),
                detail="open source-side reconciliation break",
            )
        )
    source_account = _payment_source_account(payment or {})
    for e in ev.get("statement_entries", []):
        if str(e.get("credit_debit", "")).upper() in ("D", "DEBIT", "DBIT"):
            if not source_account or _entry_account(e) != source_account:
                continue
            res.evidence.append(
                LegEvidence(
                    "settlement.inward_statement_entries",
                    f"settlement.inward_statement_entries:{e.get('id')}:debit",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(e, "value_date", "entry_date", "created_at"),
                    str(e.get("account_servicer_reference") or "") or None,
                    "source-side debit entry",
                )
            )
    if (
        report is not None
        and getattr(report, "source_state", "") == "SOURCE_DEBIT_CONFIRMED"
    ):
        res.evidence.append(
            LegEvidence(
                "pcf.engine",
                f"pcf.engine:{getattr(report, 'payment_id', 'x')}:src",
                EvidenceAuthority.DERIVED,
                None,
                detail="engine SOURCE_DEBIT_CONFIRMED",
            )
        )
    return _resolve(res)


def _destination_reconciled(
    ev: Mapping[str, List[Mapping[str, Any]]],
    report: Any,
    payment: Optional[Mapping[str, Any]] = None,
) -> LegResult:
    """§50 DESTINATION side: BANK RECEIPT + GL POST + CUSTOMER CREDIT
    + VISIBILITY + AVAILABILITY proven for the destination."""
    res = LegResult(DeliveryLeg.DESTINATION_RECONCILED, LegState.UNOBSERVED)
    for b in ev.get("breaks", []):
        res.counter_evidence.append(
            LegEvidence(
                "railsync.reconciliation_break",
                f"railsync.reconciliation_break:{b.get('id')}:dst",
                EvidenceAuthority.DERIVED,
                _ts(b, "created_at"),
                detail="open destination-side reconciliation break",
            )
        )
    payee_account = _payment_payee_account(payment or {})
    for e in ev.get("statement_entries", []):
        if str(e.get("credit_debit", "")).upper() in ("C", "CREDIT", "CRDT"):
            if not payee_account or _entry_account(e) != payee_account:
                continue
            res.evidence.append(
                LegEvidence(
                    "settlement.inward_statement_entries",
                    f"settlement.inward_statement_entries:{e.get('id')}:credit",
                    EvidenceAuthority.AUTHORITATIVE,
                    _ts(e, "value_date", "entry_date", "created_at"),
                    str(e.get("account_servicer_reference") or "") or None,
                    "destination credit entry",
                )
            )
    if report is not None and getattr(report, "destination_state", "") in (
        "DESTINATION_CREDIT_CONFIRMED",
        "BENEFICIARY_CREDITED",
    ):
        res.evidence.append(
            LegEvidence(
                "pcf.engine",
                f"pcf.engine:{getattr(report, 'payment_id', 'x')}:dst",
                EvidenceAuthority.DERIVED,
                None,
                detail=f"engine {report.destination_state}",
            )
        )
    return _resolve(res)


def _end_to_end_reconciled(
    ev: Mapping[str, List[Mapping[str, Any]]],
    report: Any,
    legs: Mapping[DeliveryLeg, LegResult],
) -> LegResult:
    """§50 END_TO_END_RECONCILED = SOURCE_RECONCILED + DESTINATION_RECONCILED
    with no open breaks. A bare internal flag can never substitute."""
    res = LegResult(DeliveryLeg.END_TO_END_RECONCILED, LegState.UNOBSERVED)
    for b in ev.get("breaks", []):
        res.counter_evidence.append(
            LegEvidence(
                "railsync.reconciliation_break",
                f"railsync.reconciliation_break:{b.get('id')}",
                EvidenceAuthority.DERIVED,
                _ts(b, "created_at"),
                detail="open reconciliation break",
            )
        )
    for f in ev.get("finality_records", []):
        if _truthy(f.get("reconciled")) and f.get("reconciliation_ref"):
            res.evidence.append(
                LegEvidence(
                    "finality.payment_finality",
                    f"finality.payment_finality:{f.get('id')}:recon",
                    EvidenceAuthority.BANK_CONFIRMED,
                    _ts(f, "reconciled_at"),
                    str(f.get("reconciliation_ref")),
                )
            )
    if (
        report is not None
        and getattr(report, "reconciliation_state", "") == "END_TO_END_RECONCILED"
        and not ev.get("breaks")
    ):
        res.evidence.append(
            LegEvidence(
                "pcf.engine",
                f"pcf.engine:{getattr(report, 'payment_id', 'x')}:e2e",
                EvidenceAuthority.DERIVED,
                None,
                detail="engine END_TO_END_RECONCILED",
            )
        )
    res = _resolve(res)
    # Both sides must independently reconcile — the E2E leg cannot be PROVEN
    # on aggregate evidence while a side is REFUTED, and is downgraded to
    # UNOBSERVED-with-note if a side is simply unobserved.
    src = legs.get(DeliveryLeg.SOURCE_RECONCILED)
    dst = legs.get(DeliveryLeg.DESTINATION_RECONCILED)
    if src and src.state == LegState.REFUTED or dst and dst.state == LegState.REFUTED:
        if not res.counter_evidence:
            res.counter_evidence.append(
                LegEvidence(
                    "pcf.engine",
                    (
                        f"pcf.engine:{getattr(report, 'payment_id', 'x')}:side-refuted"
                        if report is not None
                        else "pcf.engine:side-refuted"
                    ),
                    EvidenceAuthority.DERIVED,
                    None,
                    detail="a reconciliation side is refuted",
                )
            )
        res.state = LegState.REFUTED
        res.evidence = []
    return res


def _resolve(res: LegResult) -> LegResult:
    if res.evidence:
        res.state = LegState.PROVEN
    elif res.counter_evidence:
        res.state = LegState.REFUTED
    return res


# --------------------------------------------------------------------------
# Evidence-request vocabulary (spec §19) — observational operations only.
# These names describe what Universal Settlement may ask a Bank Agent to
# fetch; they never carry instruction authority.
# --------------------------------------------------------------------------
_LEG_REQUEST = {
    DeliveryLeg.SETTLEMENT_FINAL: "GET_SETTLEMENT_STATUS",
    DeliveryLeg.BANK_RECEIVED: "GET_TRANSACTION",
    DeliveryLeg.BANK_ACCEPTED: "GET_TRANSACTION",
    DeliveryLeg.BANK_GL_POSTED: "GET_LEDGER_ENTRY",
    DeliveryLeg.CUSTOMER_LEDGER_POSTED: "GET_TRANSACTION",
    DeliveryLeg.VISIBLE: "GET_ACCOUNT_REPORT",
    DeliveryLeg.AVAILABLE: "GET_AVAILABLE_BALANCE",
    DeliveryLeg.SPENDABLE: "GET_AVAILABLE_BALANCE",
    DeliveryLeg.SOURCE_RECONCILED: "GET_STATEMENT_ENTRY",
    DeliveryLeg.DESTINATION_RECONCILED: "GET_STATEMENT_ENTRY",
    DeliveryLeg.END_TO_END_RECONCILED: "RUN_RECONCILIATION",
}


# --------------------------------------------------------------------------
# Gate
# --------------------------------------------------------------------------
def evaluate_convergence(
    payment: Mapping[str, Any],
    ev: Mapping[str, List[Mapping[str, Any]]],
    profile: BankDeliveryFinalityProfile,
    report: Any = None,
) -> ConvergenceReport:
    """PAYMENT_DELIVERY_CONVERGENCE_GATE — evaluate the finality vector.

    ``payment``  : railsync.canonical_payment row ({} when unknown).
    ``ev``       : evidence rows keyed by kind (pg_source.collect output).
    ``profile``  : the bank's BankDeliveryFinalityProfile.
    ``report``   : optional pcf engine ConfirmationReport for recon linkage.
    """
    pid = str(payment.get("kore_id") or payment.get("uetr") or "unknown")
    uetr = str(payment.get("uetr") or "") or None

    evaluators: Dict[DeliveryLeg, Callable] = {
        DeliveryLeg.SETTLEMENT_FINAL: _settlement_final,
        DeliveryLeg.BANK_RECEIVED: _bank_received,
        DeliveryLeg.BANK_ACCEPTED: _bank_accepted,
        DeliveryLeg.BANK_GL_POSTED: _bank_gl_posted,
        DeliveryLeg.CUSTOMER_LEDGER_POSTED: _customer_ledger_posted,
        DeliveryLeg.VISIBLE: _visible,
        DeliveryLeg.AVAILABLE: _available,
    }

    legs: Dict[DeliveryLeg, LegResult] = {}
    restricted: Dict[str, bool] = {}
    for leg in _LEG_ORDER:
        if leg == DeliveryLeg.END_TO_END_RECONCILED:
            continue  # evaluated after both recon sides
        pol = profile.policy_for(leg)
        if not pol.observable:
            legs[leg] = LegResult(
                leg, LegState.UNAVAILABLE, note=pol.note or "no authorised source"
            )
            continue
        if leg == DeliveryLeg.SPENDABLE:
            res, restricted = _spendable(ev)
        elif leg == DeliveryLeg.SOURCE_RECONCILED:
            res = _source_reconciled(ev, report, payment)
        elif leg == DeliveryLeg.DESTINATION_RECONCILED:
            res = _destination_reconciled(ev, report, payment)
        elif leg == DeliveryLeg.CUSTOMER_LEDGER_POSTED:
            res = _customer_ledger_posted(ev, payment)
        else:
            res = evaluators[leg](ev)
        # Authority gate: strip evidence weaker than the profile's floor —
        # it may corroborate but cannot prove (spec §3/§16).
        res.evidence = [
            e for e in res.evidence if e.authority.satisfies(pol.min_authority)
        ]
        res = _resolve(res)
        legs[leg] = res

    e2e_pol = profile.policy_for(DeliveryLeg.END_TO_END_RECONCILED)
    if not e2e_pol.observable:
        legs[DeliveryLeg.END_TO_END_RECONCILED] = LegResult(
            DeliveryLeg.END_TO_END_RECONCILED,
            LegState.UNAVAILABLE,
            note=e2e_pol.note or "no authorised source",
        )
    else:
        res = _end_to_end_reconciled(ev, report, legs)
        res.evidence = [
            e for e in res.evidence if e.authority.satisfies(e2e_pol.min_authority)
        ]
        if res.state != LegState.REFUTED:
            res = _resolve(res)
        legs[DeliveryLeg.END_TO_END_RECONCILED] = res

    # Trace stamp — spec §4 every vector field carries the payment trace.
    trace = uetr or pid
    for res in legs.values():
        for e in list(res.evidence) + list(res.counter_evidence):
            if e.trace_id is None:
                object.__setattr__(e, "trace_id", trace)

    # Restricted markers — a proven-but-held leg is RESTRICTED, not a false leg.
    if restricted.get("posted_restricted"):
        cl = legs.get(DeliveryLeg.CUSTOMER_LEDGER_POSTED)
        if cl and cl.state == LegState.PROVEN:
            cl.state = LegState.RESTRICTED
            cl.note = "posted under active hold (POSTED_RESTRICTED)"
        sp = legs.get(DeliveryLeg.SPENDABLE)
        if sp and sp.state == LegState.PROVEN:
            sp.state = LegState.RESTRICTED
            sp.note = "spendability blocked by hold (AVAILABLE_RESTRICTED)"
        elif sp and sp.counter_evidence:
            sp.state = LegState.REFUTED
            sp.note = "active hold/lien — value not spendable"

    violations = _violations(legs, ev)
    ordering_gaps = _ordering_gaps(legs)

    proven = sum(1 for r in legs.values() if r.state == LegState.PROVEN)
    refuted = sum(1 for r in legs.values() if r.state == LegState.REFUTED)
    restricted_n = sum(1 for r in legs.values() if r.state == LegState.RESTRICTED)
    required = [l for l in _LEG_ORDER if profile.policy_for(l).observable]
    required_proven = all(legs[l].state == LegState.PROVEN for l in required)

    if violations:
        state = ConvergenceState.CONVERGENCE_EXCEPTION
    elif required and required_proven:
        state = ConvergenceState.DELIVERY_FINAL
    elif proven or restricted_n:
        state = ConvergenceState.PARTIALLY_CONVERGED
    elif payment and not refuted:
        state = ConvergenceState.CONVERGENCE_PENDING
    else:
        state = ConvergenceState.NOT_CONVERGED

    missing = [
        _LEG_REQUEST[l]
        for l in _LEG_ORDER
        if legs[l].state == LegState.UNOBSERVED and _LEG_REQUEST.get(l)
    ]

    closed = _closed_outcome(state, legs, ev)
    sla = _sla_segments(legs, profile)

    rep = ConvergenceReport(
        payment_id=pid,
        uetr=uetr,
        bank_key=profile.bank_key,
        convergence_state=state,
        vector={leg.value: legs[leg].state.value for leg in _LEG_ORDER},
        legs=legs,
        violations=violations,
        ordering_gaps=ordering_gaps,
        restricted=restricted,
        closed_outcome=closed,
        sla=sla,
        missing_evidence_requests=sorted(set(missing)),
    )
    if state == ConvergenceState.DELIVERY_FINAL:
        rep.delivery_proof = _delivery_proof(rep)
    return rep


def _violations(
    legs: Mapping[DeliveryLeg, LegResult],
    ev: Mapping[str, List[Mapping[str, Any]]],
) -> List[ConvergenceViolation]:
    """Impossible/suspicious combinations — spec §15."""
    v: List[ConvergenceViolation] = []
    s = {leg: legs[leg].state for leg in _LEG_ORDER}

    # Omega 7.7.7 v1.4: materially conflicting gpi/pacs.002/statement or
    # bank-native responses are a finality blocker in their own right. The
    # evidence rows remain preserved; convergence only records the violation
    # and fail-closed exception state. It never resolves, suppresses or
    # automatically resends either side of the contradiction.
    for conflict in detect_response_conflicts(ev):
        v.append(
            ConvergenceViolation(
                f"CONFLICTING_PAYMENT_RESPONSE_{conflict.kind}",
                conflict.detail,
            )
        )

    if (
        s[DeliveryLeg.SPENDABLE] == LegState.PROVEN
        and s[DeliveryLeg.CUSTOMER_LEDGER_POSTED] == LegState.REFUTED
    ):
        v.append(
            ConvergenceViolation(
                "SPENDABLE_WITHOUT_CUSTOMER_LEDGER",
                "spendable proven while customer-ledger posting refuted",
            )
        )
    if (
        s[DeliveryLeg.VISIBLE] == LegState.PROVEN
        and s[DeliveryLeg.BANK_GL_POSTED] == LegState.REFUTED
    ):
        v.append(
            ConvergenceViolation(
                "VISIBLE_WITHOUT_BANK_GL",
                "transaction visible while bank GL posting refuted",
            )
        )
    if (
        s[DeliveryLeg.END_TO_END_RECONCILED] == LegState.PROVEN
        and legs[DeliveryLeg.END_TO_END_RECONCILED].counter_evidence
    ):
        v.append(
            ConvergenceViolation(
                "RECONCILED_WITH_OPEN_BREAK",
                "end-to-end reconciled asserted while breaks are open",
            )
        )
    if s[DeliveryLeg.AVAILABLE] == LegState.PROVEN and any(
        legs[DeliveryLeg.SPENDABLE].counter_evidence
    ):
        v.append(
            ConvergenceViolation(
                "AVAILABLE_UNDER_HOLD",
                "available balance reported while a hold/lien is evidenced",
            )
        )
    if (
        s[DeliveryLeg.SETTLEMENT_FINAL] == LegState.REFUTED
        and s[DeliveryLeg.CUSTOMER_LEDGER_POSTED] == LegState.PROVEN
    ):
        v.append(
            ConvergenceViolation(
                "CREDIT_WITHOUT_SETTLEMENT",
                "beneficiary credit proven while settlement was refuted",
            )
        )
    if (
        s[DeliveryLeg.BANK_ACCEPTED] == LegState.REFUTED
        and s[DeliveryLeg.SETTLEMENT_FINAL] == LegState.PROVEN
    ):
        v.append(
            ConvergenceViolation(
                "SETTLEMENT_AFTER_BANK_REJECTION",
                "settlement final proven while bank acceptance refuted",
            )
        )
    if (
        s[DeliveryLeg.SPENDABLE] == LegState.PROVEN
        and s[DeliveryLeg.VISIBLE] == LegState.REFUTED
    ):
        v.append(
            ConvergenceViolation(
                "SPENDABLE_WITHOUT_VISIBILITY",
                "spendable proven while visibility refuted",
            )
        )
    return v


def _ordering_gaps(legs: Mapping[DeliveryLeg, LegResult]) -> List[str]:
    """Later leg PROVEN while an earlier observable leg is UNOBSERVED.

    Not a violation — the earlier leg may be genuinely satisfied but
    unobservable through current feeds. Recorded so the gap is visible
    instead of silently skipped (spec §13/§15).
    """
    gaps: List[str] = []
    for i, leg in enumerate(_CAUSAL_ORDER):
        if legs.get(leg) is None or legs[leg].state != LegState.UNOBSERVED:
            continue
        if any(
            legs[l].state in (LegState.PROVEN, LegState.RESTRICTED)
            for l in _CAUSAL_ORDER[i + 1 :]
            if l in legs
        ):
            gaps.append(f"{leg.value}: unobserved while later leg proven")
    return gaps


def _closed_outcome(
    state: ConvergenceState,
    legs: Mapping[DeliveryLeg, LegResult],
    ev: Mapping[str, List[Mapping[str, Any]]],
) -> ClosedOutcome:
    """CLOSED means closed — DELIVERY_FINAL + recon policy, or an explicit
    alternative terminal outcome (spec §20)."""
    if state == ConvergenceState.DELIVERY_FINAL:
        return ClosedOutcome.CLOSED_DELIVERED
    if ev.get("reversals"):
        return ClosedOutcome.CLOSED_REVERSED
    if legs[DeliveryLeg.SETTLEMENT_FINAL].state == LegState.REFUTED:
        return ClosedOutcome.CLOSED_REJECTED
    if state == ConvergenceState.CONVERGENCE_EXCEPTION:
        return ClosedOutcome.CLOSED_EXCEPTION
    return ClosedOutcome.OPEN


def _sla_segments(
    legs: Mapping[DeliveryLeg, LegResult],
    profile: BankDeliveryFinalityProfile,
) -> Dict[str, Any]:
    """Per-segment convergence latency (spec §14) + the headline KPI
    settlementFinal → deliveryFinal."""
    targets = dict(DEFAULT_SLA_SEGMENTS)
    targets.update(profile.expected_segment_seconds or {})
    stamps = {leg: legs[leg].proven_at for leg in _LEG_ORDER}
    parsed = {leg: _parse_ts(ts) for leg, ts in stamps.items()}

    segments: Dict[str, Any] = {}
    pairs = [
        (DeliveryLeg.BANK_RECEIVED, DeliveryLeg.BANK_ACCEPTED),
        (DeliveryLeg.BANK_ACCEPTED, DeliveryLeg.SETTLEMENT_FINAL),
        (DeliveryLeg.SETTLEMENT_FINAL, DeliveryLeg.BANK_GL_POSTED),
        (DeliveryLeg.BANK_GL_POSTED, DeliveryLeg.CUSTOMER_LEDGER_POSTED),
        (DeliveryLeg.CUSTOMER_LEDGER_POSTED, DeliveryLeg.VISIBLE),
        (DeliveryLeg.VISIBLE, DeliveryLeg.AVAILABLE),
        (DeliveryLeg.AVAILABLE, DeliveryLeg.SPENDABLE),
        (DeliveryLeg.SPENDABLE, DeliveryLeg.END_TO_END_RECONCILED),
    ]
    for a, b in pairs:
        key = f"{a.value}->{b.value}"
        if parsed[a] and parsed[b]:
            secs = (parsed[b] - parsed[a]).total_seconds()
            target = targets.get(key)
            segments[key] = {
                "seconds": secs,
                "targetSeconds": target,
                "breached": target is not None and secs > target,
            }
        else:
            segments[key] = {"seconds": None, "targetSeconds": targets.get(key)}

    anchor = parsed[DeliveryLeg.SETTLEMENT_FINAL]
    last = max((t for t in parsed.values() if t), default=None)
    e2e_key = "settlementFinal->deliveryFinal"
    if anchor and last and last >= anchor:
        secs = (last - anchor).total_seconds()
        segments[e2e_key] = {
            "seconds": secs,
            "targetSeconds": targets.get(e2e_key),
            "breached": secs > targets[e2e_key],
        }
    else:
        segments[e2e_key] = {
            "seconds": None,
            "targetSeconds": targets.get(e2e_key),
        }
    return {"segments": segments}


def _delivery_proof(rep: ConvergenceReport) -> Dict[str, Any]:
    """PaymentDeliveryProof — immutable evidence carrier (spec §10).

    Canonical-JSON SHA-256 over every leg's evidence set. The hash is the
    integrity anchor; callers persist the object verbatim (append-only).
    """
    body: Dict[str, Any] = {
        "schemaVersion": "1.0",
        "proofType": "PaymentDeliveryProof",
        "paymentId": rep.payment_id,
        "uetr": rep.uetr,
        "bank": rep.bank_key,
        "vector": dict(rep.vector),
        "legs": {
            leg.value: {
                "provenAt": res.proven_at,
                "evidence": [
                    {
                        "source": e.source,
                        "evidenceId": e.evidence_id,
                        "authority": e.authority.value,
                        "capturedAt": e.captured_at,
                        "reference": e.reference,
                    }
                    for e in res.evidence
                ],
            }
            for leg, res in rep.legs.items()
        },
        "sla": dict(rep.sla),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    body["proofHash"] = hashlib.sha256(canonical.encode()).hexdigest()
    return body
