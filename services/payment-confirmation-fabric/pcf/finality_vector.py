"""Payment Finality Vector — the shared, dimensioned finality contract.

Projects the PCF delivery convergence report (``convergence.py``) and, when
supplied, the Ledger Truth decision (``ledger_truth.py``) onto the ten
directive dimensions. Each dimension carries status, evidence references,
source authority, timestamp, verification outcome, assurance and the
outstanding conditions that keep it open.

Rules
-----
* Pure projection: no I/O, no evidence is created. A dimension without
  authority-sufficient evidence is ``PENDING_EVIDENCE`` — never assumed.
* Internal state (a ``POSTED`` flag, Universal Settlement success, forced
  credits) cannot satisfy any external dimension; that is already enforced by
  the convergence gate's ``INTERNAL_SOURCES`` stripping and is not relaxed here.
* Duplicate evidence for the same external reference collapses to one fact
  (idempotent); two *different* confirmed settlement or credit references for
  one payment are ``DISPUTED`` and escalate — never silently picked.
* ``vectorId`` is a deterministic hash of the dimension statuses and evidence
  references, so replays of the same evidence produce the same id.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .convergence import (
    _LEG_REQUEST,
    ConvergenceReport,
    ConvergenceState,
    DeliveryLeg,
    EvidenceAuthority,
    LegEvidence,
    LegResult,
    LegState,
)

SCHEMA_VERSION = "payment-finality-vector.v1"


class Dimension(str, Enum):
    INSTRUCTION_VALIDITY = "instructionValidity"
    INSTRUCTION_ACCEPTANCE = "instructionAcceptance"
    BANK_PROCESSING = "bankProcessing"
    INTERBANK_SETTLEMENT = "interbankSettlement"
    BENEFICIARY_CREDIT = "beneficiaryCredit"
    LEDGER_RECONCILIATION = "ledgerReconciliation"
    LIQUIDITY_AVAILABILITY = "liquidityAvailability"
    EVIDENCE_AUTHENTICITY = "evidenceAuthenticity"
    COMPLIANCE_AUTHORIZATION = "complianceAuthorization"
    FINALITY_ASSESSMENT = "finalityAssessment"


class DimensionStatus(str, Enum):
    VERIFIED = "VERIFIED"
    PENDING_EVIDENCE = "PENDING_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    EVIDENCE_UNAVAILABLE = "EVIDENCE_UNAVAILABLE"  # no authorised source exists
    RESTRICTED = "RESTRICTED"
    REFUTED = "REFUTED"
    DISPUTED = "DISPUTED"


class VerificationOutcome(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class FinalityState(str, Enum):
    FINAL = "FINAL"
    NOT_FINAL = "NOT_FINAL"
    DISPUTED = "DISPUTED"
    REFUTED = "REFUTED"


_OUTCOME = {
    DimensionStatus.VERIFIED: VerificationOutcome.PASS,
    DimensionStatus.REFUTED: VerificationOutcome.FAIL,
    DimensionStatus.DISPUTED: VerificationOutcome.FAIL,
}

# Directive dimension -> convergence legs that must all be PROVEN.
DIMENSION_LEGS: Mapping[Dimension, Tuple[DeliveryLeg, ...]] = {
    Dimension.INSTRUCTION_ACCEPTANCE: (
        DeliveryLeg.BANK_RECEIVED,
        DeliveryLeg.BANK_ACCEPTED,
    ),
    Dimension.BANK_PROCESSING: (DeliveryLeg.BANK_GL_POSTED,),
    Dimension.INTERBANK_SETTLEMENT: (DeliveryLeg.SETTLEMENT_FINAL,),
    Dimension.BENEFICIARY_CREDIT: (
        DeliveryLeg.CUSTOMER_LEDGER_POSTED,
        DeliveryLeg.VISIBLE,
    ),
    Dimension.LEDGER_RECONCILIATION: (
        DeliveryLeg.SOURCE_RECONCILED,
        DeliveryLeg.DESTINATION_RECONCILED,
        DeliveryLeg.END_TO_END_RECONCILED,
    ),
    Dimension.LIQUIDITY_AVAILABILITY: (DeliveryLeg.AVAILABLE, DeliveryLeg.SPENDABLE),
}

# Sources whose distinct confirmed references for one payment mean a possible
# duplicate settlement / duplicate credit rather than corroboration.
_SINGLE_FACT_SOURCES: Mapping[Dimension, frozenset] = {
    Dimension.INTERBANK_SETTLEMENT: frozenset({"settlement.settlement_confirmation"}),
    Dimension.BENEFICIARY_CREDIT: frozenset({"settlement.inward_statement_entries"}),
}

_STRONG = (EvidenceAuthority.AUTHORITATIVE, EvidenceAuthority.BANK_CONFIRMED)
# Legs asserting bank-side truth; each must rest on at least one bank-originated
# or bank-referenced item. Visibility/availability are channel observations by nature.
_BANK_TRUTH_LEGS = (
    DeliveryLeg.BANK_ACCEPTED,
    DeliveryLeg.SETTLEMENT_FINAL,
    DeliveryLeg.BANK_GL_POSTED,
    DeliveryLeg.CUSTOMER_LEDGER_POSTED,
)
_ASSURANCE_ORDER = ("NONE", "LOW", "MEDIUM", "HIGH")


@dataclass
class DimensionAssessment:
    dimension: Dimension
    status: DimensionStatus
    evidence_references: List[str] = field(default_factory=list)
    source_authority: Optional[str] = None
    timestamp: Optional[str] = None
    assurance: str = "NONE"
    outstanding_conditions: List[str] = field(default_factory=list)
    duplicates_collapsed: int = 0

    @property
    def verification_outcome(self) -> VerificationOutcome:
        return _OUTCOME.get(self.status, VerificationOutcome.INCONCLUSIVE)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "evidenceReferences": list(self.evidence_references),
            "sourceAuthority": self.source_authority,
            "timestamp": self.timestamp,
            "verificationOutcome": self.verification_outcome.value,
            "assurance": self.assurance,
            "outstandingConditions": list(self.outstanding_conditions),
            "duplicatesCollapsed": self.duplicates_collapsed,
        }


@dataclass
class PaymentFinalityVector:
    payment_id: str
    uetr: Optional[str]
    bank_key: str
    convergence_state: str
    dimensions: Dict[Dimension, DimensionAssessment]
    finality_state: FinalityState
    vector_id: str
    escalations: List[str] = field(default_factory=list)
    evaluated_at: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "schemaVersion": SCHEMA_VERSION,
            "vectorId": self.vector_id,
            "paymentId": self.payment_id,
            "uetr": self.uetr,
            "bank": self.bank_key,
            "convergenceState": self.convergence_state,
            "finalityState": self.finality_state.value,
            "final": self.finality_state is FinalityState.FINAL,
            "dimensions": {d.value: a.as_dict() for d, a in self.dimensions.items()},
            "escalations": list(self.escalations),
            "evaluatedAt": self.evaluated_at,
        }


def _evidence_key(e: LegEvidence) -> Tuple[str, str]:
    return (e.source, e.reference or e.evidence_id)


def _assurance(evidence: Sequence[LegEvidence]) -> str:
    if not evidence:
        return "NONE"
    return min((e.confidence for e in evidence), key=_ASSURANCE_ORDER.index)


def _weakest_authority(evidence: Sequence[LegEvidence]) -> Optional[str]:
    if not evidence:
        return None
    return min(evidence, key=lambda e: e.authority.rank).authority.value


def _dedupe(evidence: Iterable[LegEvidence]) -> Tuple[List[LegEvidence], int]:
    seen: Dict[Tuple[str, str], LegEvidence] = {}
    dupes = 0
    for e in evidence:
        k = _evidence_key(e)
        if k in seen:
            dupes += 1
            continue
        seen[k] = e
    return list(seen.values()), dupes


def _from_legs(
    dim: Dimension, legs: Mapping[DeliveryLeg, LegResult]
) -> DimensionAssessment:
    results = [legs[l] for l in DIMENSION_LEGS[dim] if l in legs]
    proving, dupes = _dedupe(e for r in results for e in r.evidence)
    a = DimensionAssessment(
        dim, DimensionStatus.PENDING_EVIDENCE, duplicates_collapsed=dupes
    )
    a.evidence_references = sorted({ref for _, ref in map(_evidence_key, proving)})
    a.source_authority = _weakest_authority(proving)
    stamps = [r.proven_at for r in results if r.proven_at]
    a.timestamp = max(stamps) if stamps else None

    states = [r.state for r in results]
    missing_legs = [leg for leg in DIMENSION_LEGS[dim] if leg not in legs]
    for leg in missing_legs:
        a.outstanding_conditions.append(f"{leg.value}: missing from convergence report")
    for r in results:
        if r.state != LegState.PROVEN:
            req = _LEG_REQUEST.get(r.leg)
            cond = f"{r.leg.value}: {r.state.value}"
            if r.note:
                cond += f" ({r.note})"
            if req and r.state == LegState.UNOBSERVED:
                cond += f" — evidence request {req}"
            a.outstanding_conditions.append(cond)

    single = _SINGLE_FACT_SOURCES.get(dim)
    if single:
        refs = {e.reference for e in proving if e.source in single and e.reference}
        if len(refs) > 1:
            a.status = DimensionStatus.DISPUTED
            a.outstanding_conditions.append(
                f"{len(refs)} distinct confirmed references from one source "
                f"({', '.join(sorted(refs))}) — possible duplicate; investigation required"
            )
            return a

    if LegState.REFUTED in states:
        a.status = DimensionStatus.REFUTED
    elif not missing_legs and states and all(s == LegState.PROVEN for s in states):
        a.status = DimensionStatus.VERIFIED
        a.assurance = _assurance(proving)
    elif (
        not missing_legs
        and states
        and all(s in (LegState.PROVEN, LegState.RESTRICTED) for s in states)
    ):
        a.status = DimensionStatus.RESTRICTED
        a.assurance = _assurance(proving)
    elif not missing_legs and states and all(s == LegState.UNAVAILABLE for s in states):
        a.status = DimensionStatus.EVIDENCE_UNAVAILABLE
    return a


def _from_attestation(
    dim: Dimension,
    attestation: Optional[Mapping[str, Any]],
    *,
    pass_values: frozenset,
    fail_values: frozenset,
    missing: str,
) -> DimensionAssessment:
    """Instruction validity / compliance authorization are attested by the
    owning control (validator, compliance engine) — never defaulted."""
    a = DimensionAssessment(dim, DimensionStatus.PENDING_EVIDENCE)
    if not attestation:
        a.outstanding_conditions.append(missing)
        return a
    outcome = str(attestation.get("outcome") or "").upper()
    ref = attestation.get("reference")
    a.evidence_references = [str(ref)] if ref else []
    a.source_authority = attestation.get("authority")
    a.timestamp = attestation.get("at")
    if not ref:
        a.status = DimensionStatus.INSUFFICIENT_EVIDENCE
        a.outstanding_conditions.append("attestation has no evidence reference")
    elif outcome in pass_values:
        a.status = DimensionStatus.VERIFIED
        a.assurance = "MEDIUM"
    elif outcome in fail_values:
        a.status = DimensionStatus.REFUTED
        a.outstanding_conditions.append(f"attested outcome {outcome}")
    else:
        a.outstanding_conditions.append(
            f"attested outcome {outcome or 'UNKNOWN'} is not decisive"
        )
    return a


def _authenticity(conv: ConvergenceReport) -> DimensionAssessment:
    a = DimensionAssessment(
        Dimension.EVIDENCE_AUTHENTICITY, DimensionStatus.PENDING_EVIDENCE
    )
    proving, _ = _dedupe(e for r in conv.legs.values() for e in r.evidence)
    a.source_authority = _weakest_authority(proving)
    if conv.violations:
        a.status = DimensionStatus.DISPUTED
        a.outstanding_conditions += [f"{v.rule}: {v.detail}" for v in conv.violations]
        return a
    if not proving:
        a.outstanding_conditions.append(
            "no authority-sufficient external evidence collected"
        )
        return a
    weak = [
        leg.value
        for leg in _BANK_TRUTH_LEGS
        if conv.legs.get(leg) is not None
        and conv.legs[leg].state == LegState.PROVEN
        and not any(e.authority in _STRONG for e in conv.legs[leg].evidence)
    ]
    a.assurance = (
        _assurance([e for e in proving if e.authority in _STRONG])
        if not weak
        else "MEDIUM"
    )
    if weak:
        a.status = DimensionStatus.INSUFFICIENT_EVIDENCE
        a.outstanding_conditions.append(
            "bank-truth legs backed only by channel observation, not bank-authenticated evidence: "
            + ", ".join(weak)
        )
    else:
        # A source classification is not cryptographic institutional provenance.
        # This projection has no authenticated message verifier input.
        a.status = DimensionStatus.INSUFFICIENT_EVIDENCE
    a.outstanding_conditions.append(
        "message-level authentication (SWIFT MAC/PKI signature) is not verified by PCF"
    )
    return a


def _finality(
    conv: ConvergenceReport,
    dims: Mapping[Dimension, DimensionAssessment],
    decision: Any,
) -> Tuple[DimensionAssessment, FinalityState]:
    a = DimensionAssessment(
        Dimension.FINALITY_ASSESSMENT, DimensionStatus.PENDING_EVIDENCE
    )
    stamps = [x.timestamp for x in dims.values() if x.timestamp]
    a.timestamp = max(stamps) if stamps else None
    open_dims = [d for d, x in dims.items() if x.status is not DimensionStatus.VERIFIED]
    a.outstanding_conditions = [f"{d.value}: {dims[d].status.value}" for d in open_dims]

    conflicts = (
        list(getattr(decision, "conflicts", []) or []) if decision is not None else []
    )
    if decision is not None and conflicts:
        a.outstanding_conditions.append(
            f"ledger truth conflicts: {', '.join(c.kind for c in conflicts)}"
        )
    if (
        any(dims[d].status in (DimensionStatus.DISPUTED,) for d in open_dims)
        or conflicts
    ):
        a.status = DimensionStatus.DISPUTED
        return a, FinalityState.DISPUTED
    if any(dims[d].status is DimensionStatus.REFUTED for d in open_dims):
        a.status = DimensionStatus.REFUTED
        return a, FinalityState.REFUTED
    if decision is not None:
        from .ledger_truth import finality_permitted

        if not finality_permitted(decision):
            a.outstanding_conditions.append(
                f"ledger truth finality {decision.finality_state.value} ({decision.display_state})"
            )
            return a, FinalityState.NOT_FINAL
    if conv.convergence_state is ConvergenceState.DELIVERY_FINAL and not open_dims:
        a.status = DimensionStatus.VERIFIED
        a.assurance = min((dims[d].assurance for d in dims), key=_ASSURANCE_ORDER.index)
        return a, FinalityState.FINAL
    if conv.convergence_state is not ConvergenceState.DELIVERY_FINAL:
        a.outstanding_conditions.append(f"convergence {conv.convergence_state.value}")
    return a, FinalityState.NOT_FINAL


def _vector_id(
    payment_id: str, uetr: Optional[str], dims: Mapping[Dimension, DimensionAssessment]
) -> str:
    canon = {
        "p": payment_id,
        "u": uetr,
        "d": {
            d.value: [a.status.value, sorted(a.evidence_references)]
            for d, a in dims.items()
        },
    }
    return hashlib.sha256(json.dumps(canon, sort_keys=True).encode()).hexdigest()


_VALIDITY_PASS = frozenset({"VALID", "PASS", "PASSED"})
_VALIDITY_FAIL = frozenset({"INVALID", "FAIL", "FAILED", "REJECTED"})
_COMPLIANCE_PASS = frozenset({"APPROVED", "CLEARED", "PASS"})
_COMPLIANCE_FAIL = frozenset({"REJECTED", "BLOCKED", "DENIED", "FAIL"})


def build_finality_vector(
    convergence: ConvergenceReport,
    *,
    ledger_decision: Any = None,
    instruction_validation: Optional[Mapping[str, Any]] = None,
    compliance_authorization: Optional[Mapping[str, Any]] = None,
    now: Optional[datetime] = None,
) -> PaymentFinalityVector:
    """Build the vector. Attestations are ``{outcome, reference, authority, at}``."""
    dims: Dict[Dimension, DimensionAssessment] = {}
    dims[Dimension.INSTRUCTION_VALIDITY] = _from_attestation(
        Dimension.INSTRUCTION_VALIDITY,
        instruction_validation,
        pass_values=_VALIDITY_PASS,
        fail_values=_VALIDITY_FAIL,
        missing="no instruction validation attestation supplied",
    )
    for dim in DIMENSION_LEGS:
        dims[dim] = _from_legs(dim, convergence.legs)
    dims[Dimension.EVIDENCE_AUTHENTICITY] = _authenticity(convergence)
    dims[Dimension.COMPLIANCE_AUTHORIZATION] = _from_attestation(
        Dimension.COMPLIANCE_AUTHORIZATION,
        compliance_authorization,
        pass_values=_COMPLIANCE_PASS,
        fail_values=_COMPLIANCE_FAIL,
        missing="no compliance authorization evidence supplied",
    )
    fin, state = _finality(convergence, dims, ledger_decision)
    dims[Dimension.FINALITY_ASSESSMENT] = fin
    ordered = {d: dims[d] for d in Dimension}

    escalations = [
        f"{d.value}:{a.status.value}"
        for d, a in ordered.items()
        if a.status in (DimensionStatus.DISPUTED, DimensionStatus.REFUTED)
        and d is not Dimension.FINALITY_ASSESSMENT
    ]
    return PaymentFinalityVector(
        payment_id=convergence.payment_id,
        uetr=convergence.uetr,
        bank_key=convergence.bank_key,
        convergence_state=convergence.convergence_state.value,
        dimensions=ordered,
        finality_state=state,
        vector_id=_vector_id(convergence.payment_id, convergence.uetr, ordered),
        escalations=escalations,
        evaluated_at=(now or datetime.now(timezone.utc)).isoformat(),
    )
