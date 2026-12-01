"""Payment Finality Vector — directive §11 dimensions and Scenarios B, C, E.

Invariant: the vector only reports what evidence proves. Missing evidence is
reported as missing, internal POSTED never becomes beneficiary credit, and
duplicate settlement evidence is idempotent while conflicting duplicates
escalate.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from pcf.convergence import evaluate_convergence  # noqa: E402
from pcf.finality_vector import (  # noqa: E402
    Dimension,
    DimensionStatus,
    FinalityState,
    build_finality_vector,
)
from test_convergence import (  # noqa: E402
    AVAILABLE,
    BANK_ACK,
    CUST_CREDITED,
    DEFAULT,
    GL_POSTED,
    PAYMENT,
    RECONCILED,
    SETTLED,
    VISIBLE,
    _merge,
)

VALID = {
    "outcome": "VALID",
    "reference": "VAL-1",
    "authority": "pcf.validator",
    "at": "2026-10-02T09:59:00Z",
}
APPROVED = {
    "outcome": "APPROVED",
    "reference": "CMP-1",
    "authority": "compliance",
    "at": "2026-10-02T09:59:10Z",
}
FULL = (BANK_ACK, SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE, RECONCILED)


def _vector(ev, payment=PAYMENT, **kw):
    return build_finality_vector(evaluate_convergence(payment, ev, DEFAULT), **kw)


def _status(v, dim):
    return v.dimensions[dim].status


def test_vector_has_all_ten_dimensions_with_required_fields():
    d = _vector({}).as_dict()
    assert d["schemaVersion"] == "payment-finality-vector.v1"
    assert list(d["dimensions"]) == [x.value for x in Dimension]
    for body in d["dimensions"].values():
        assert set(body) >= {
            "status",
            "evidenceReferences",
            "sourceAuthority",
            "timestamp",
            "verificationOutcome",
            "assurance",
            "outstandingConditions",
        }


def test_classified_evidence_with_attestations_is_not_authenticated_finality():
    v = _vector(
        _merge(*FULL), instruction_validation=VALID, compliance_authorization=APPROVED
    )
    assert v.finality_state is FinalityState.NOT_FINAL
    assert (
        _status(v, Dimension.EVIDENCE_AUTHENTICITY)
        is DimensionStatus.INSUFFICIENT_EVIDENCE
    )
    assert v.as_dict()["final"] is False


def test_missing_required_leg_cannot_be_verified():
    from pcf.convergence import DeliveryLeg
    from pcf.finality_vector import _from_legs

    conv = evaluate_convergence(PAYMENT, _merge(*FULL), DEFAULT)
    incomplete = dict(conv.legs)
    incomplete.pop(DeliveryLeg.VISIBLE)
    assessment = _from_legs(Dimension.BENEFICIARY_CREDIT, incomplete)
    assert assessment.status is not DimensionStatus.VERIFIED
    assert any(
        "missing from convergence report" in c
        for c in assessment.outstanding_conditions
    )


def test_full_evidence_without_compliance_attestation_is_not_final():
    v = _vector(_merge(*FULL), instruction_validation=VALID)
    assert (
        _status(v, Dimension.COMPLIANCE_AUTHORIZATION)
        is DimensionStatus.PENDING_EVIDENCE
    )
    assert v.finality_state is FinalityState.NOT_FINAL


def test_gl_posting_backed_only_by_observation_is_not_authenticated():
    """A statement-feed observation alone cannot authenticate a bank GL posting."""
    gl_observed = {"posting_visibility": GL_POSTED["posting_visibility"]}
    ev = _merge(
        BANK_ACK, SETTLED, gl_observed, CUST_CREDITED, VISIBLE, AVAILABLE, RECONCILED
    )
    v = _vector(ev, instruction_validation=VALID, compliance_authorization=APPROVED)
    auth = v.dimensions[Dimension.EVIDENCE_AUTHENTICITY]
    assert auth.status is DimensionStatus.INSUFFICIENT_EVIDENCE
    assert any("bankGlPosted" in c for c in auth.outstanding_conditions)
    assert any("MAC" in c for c in auth.outstanding_conditions)
    assert v.finality_state is FinalityState.NOT_FINAL


# ------------------------------------------- Scenario B: missing bank ack ---


def test_scenario_b_missing_bank_ack_is_reported_not_filled():
    v = _vector(_merge(SETTLED, GL_POSTED))
    acc = v.dimensions[Dimension.INSTRUCTION_ACCEPTANCE]
    assert acc.status is DimensionStatus.PENDING_EVIDENCE
    assert acc.evidence_references == []
    assert any(
        "bankAccepted" in c and "GET_TRANSACTION" in c
        for c in acc.outstanding_conditions
    )
    assert v.finality_state is FinalityState.NOT_FINAL
    assert not v.as_dict()["final"]


# --------------------- Scenario C: internal POSTED, external credit unknown ---


def test_scenario_c_internal_posted_never_claims_credit_or_spendability():
    payment = dict(PAYMENT, finality_state="POSTED", reconciliation_status="MATCHED")
    internal = {
        "finality_records": [
            {
                "id": "f9",
                "subledger_posted": True,
                "subledger_posting_ref": None,
                "client_can_withdraw": False,
                "is_visible_in_portal": False,
            }
        ],
        "posting_visibility": [
            {
                "id": 9,
                "source": "UNIVERSAL_SETTLEMENT",
                "statement_ref": "US-1",
                "is_customer_visible": True,
                "available_balance_indicated": True,
            }
        ],
    }
    v = _vector(_merge(BANK_ACK, SETTLED, internal), payment=payment)
    assert _status(v, Dimension.BENEFICIARY_CREDIT) is DimensionStatus.PENDING_EVIDENCE
    assert (
        _status(v, Dimension.LIQUIDITY_AVAILABILITY) is DimensionStatus.PENDING_EVIDENCE
    )
    assert v.dimensions[Dimension.BENEFICIARY_CREDIT].evidence_references == []
    assert v.finality_state is FinalityState.NOT_FINAL


# -------------------------------------- Scenario E: duplicate settlement ---


def test_scenario_e_replayed_settlement_event_is_idempotent():
    once = _vector(_merge(*FULL))
    replay = dict(SETTLED["settlement_confirmations"][0])
    resent = dict(replay, id=2, confirmed_at="2026-10-02T10:00:03Z")
    twice = _vector(_merge(*FULL, {"settlement_confirmations": [replay, resent]}))
    assert twice.vector_id == once.vector_id
    s = twice.dimensions[Dimension.INTERBANK_SETTLEMENT]
    assert s.status is DimensionStatus.VERIFIED
    assert s.duplicates_collapsed >= 1
    assert (
        s.evidence_references
        == once.dimensions[Dimension.INTERBANK_SETTLEMENT].evidence_references
    )


def test_scenario_e_distinct_settlement_refs_escalate_as_disputed():
    second = dict(
        SETTLED["settlement_confirmations"][0], id=3, clearing_ref="SAMOS-99999"
    )
    v = _vector(
        _merge(*FULL, {"settlement_confirmations": [second]}),
        instruction_validation=VALID,
        compliance_authorization=APPROVED,
    )
    assert _status(v, Dimension.INTERBANK_SETTLEMENT) is DimensionStatus.DISPUTED
    assert "interbankSettlement:DISPUTED" in v.escalations
    assert v.finality_state is FinalityState.DISPUTED


def test_scenario_e_duplicate_beneficiary_credit_is_disputed():
    dup = dict(
        CUST_CREDITED["statement_entries"][0],
        id=55,
        account_servicer_reference="BEN-CR-2",
    )
    v = _vector(_merge(*FULL, {"statement_entries": [dup]}))
    assert _status(v, Dimension.BENEFICIARY_CREDIT) is DimensionStatus.DISPUTED
    assert v.finality_state is FinalityState.DISPUTED


# ---------------------------------------------------------- attestations ---


def test_attestation_without_reference_is_insufficient():
    v = _vector({}, compliance_authorization={"outcome": "APPROVED"})
    assert (
        _status(v, Dimension.COMPLIANCE_AUTHORIZATION)
        is DimensionStatus.INSUFFICIENT_EVIDENCE
    )


def test_compliance_rejection_refutes_finality():
    v = _vector(
        _merge(*FULL),
        instruction_validation=VALID,
        compliance_authorization={"outcome": "BLOCKED", "reference": "CMP-9"},
    )
    assert _status(v, Dimension.COMPLIANCE_AUTHORIZATION) is DimensionStatus.REFUTED
    assert v.finality_state is FinalityState.REFUTED


def test_vector_id_is_deterministic_and_excludes_evaluation_time():
    a = _vector(_merge(*FULL)).as_dict()
    b = _vector(_merge(*FULL)).as_dict()
    assert a["vectorId"] == b["vectorId"]
