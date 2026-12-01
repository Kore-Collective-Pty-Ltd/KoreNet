"""Assurance-layer tests — OmegaFinal Master Addendum §64 acceptance cases.

Covers: flight recorder tamper-evidence + corrections, protected-cohort
exact-identifier matching, hold classification/ageing, blocking localisation,
route mutation, failover gate (incl. §64 tests 17/18), false DELIVERY_FINAL
rejection (test 19), selective-treatment statistics, case lifecycle.
"""
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.


import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import assurance  # noqa: E402
from pcf.assurance import CaseRegister  # noqa: E402
from pcf.convergence import ConvergenceState, evaluate_convergence  # noqa: E402
from pcf.flightrecorder import FlightRecorder  # noqa: E402
from pcf.profiles import PROFILES  # noqa: E402
from pcf.protected import ProtectedAssuranceRegistry  # noqa: E402

DEFAULT = PROFILES["default"]


# ------------------------------------------------------------ flight recorder

def test_recorder_chain_is_tamper_evident():
    rec = FlightRecorder("PAY-1")
    rec.record("CREATED", {"amount": 100}, actor="svc")
    rec.record("BANK_ACCEPTED", {"ack": "A1"}, actor="svc")
    assert rec.verify_chain() is True
    # tamper with a historical event
    ev = rec._events[1]
    rec._events[1] = type(ev)(
        ev.seq, ev.event_type, ev.at, ev.actor, {"amount": 999},
        ev.correlation_id, ev.prev_hash, ev.hash,
    )
    assert rec.verify_chain() is False


def test_recorder_correction_is_append_only():
    rec = FlightRecorder("PAY-2")
    e1 = rec.record("ROUTED", {"rail": "SAMOS_RTGS"}, actor="svc")
    c = rec.correct(e1.seq, {"rail": "PASA_EFT"}, reason="route corrected",
                    authorised_by="ops@kore")
    assert c.event_type == "CORRECTION_EVENT"
    assert c.payload["originalSeq"] == e1.seq
    # original record intact
    assert rec._events[e1.seq].payload["rail"] == "SAMOS_RTGS"
    assert rec.verify_chain() is True


def test_recorder_lifecycle_marks():
    rec = FlightRecorder("PAY-3")
    rec.record("CREATED", {}, actor="svc")
    rec.record("SETTLEMENT_FINAL", {"ref": "X"}, actor="svc")
    marks = rec.lifecycle_marks()
    assert "CREATED" in marks and "SETTLEMENT_FINAL" in marks


# -------------------------------------------------------- protected matching

def _registry():
    return ProtectedAssuranceRegistry.load(
        os.path.join(
            os.path.dirname(__file__),
            "../../../config/omegafinal/protected-transaction-assurance.v1.yaml",
        )
    )


def test_protected_match_exact_identifiers_only():
    reg = _registry()
    m = reg.resolve({"payee_identifier": "EMP-004"})
    assert m is not None and m.entity.entity_id == "PTA-LLAVI"
    m2 = reg.resolve({"payee_identifier": "BEN-SBZA-10277185279"})
    assert m2 is not None and m2.entity.entity_id == "PTA-BWM"
    m3 = reg.resolve({"payer_identifier": "KORE-ENT-058F062B-0E5A"})
    assert m3 is not None and m3.entity.entity_id == "PTA-KORECOLLECTIVE"


def test_protected_never_matches_fuzzy_name():
    reg = _registry()
    # legal name alone must never place a payment under protection
    assert reg.resolve({"payee_identifier": "Lara Lavi"}) is None
    assert reg.resolve({"payee_identifier": "EMP-999"}) is None
    assert reg.resolve({}) is None


def test_protected_config_hash_present():
    reg = _registry()
    assert len(reg.config_hash) == 64
    assert reg.descriptor()["entityCount"] == 13
    assert reg.descriptor()["declaredCount"] == 2  # KoreNation + KoreChain


# ------------------------------------------------------------- hold awareness

def test_hold_classification_and_ageing():
    assert assurance.classify_hold("COMPLIANCE_REVIEW") == "COMPLIANCE_REVIEW"
    assert assurance.classify_hold("SANCTIONS") == "SANCTIONS_REVIEW"
    assert assurance.classify_hold("WEIRD-CODE-9") == "UNKNOWN_HOLD"
    assert assurance.classify_hold(None) == "UNKNOWN_HOLD"
    assert assurance.age_bucket(0.5) == "<1m"
    assert assurance.age_bucket(3) == "1-5m"
    assert assurance.age_bucket(45) == "30-60m"
    assert assurance.age_bucket(1500) == ">24h"


def test_reason_provenance_preserves_bank_reason():
    rp = assurance.reason_from_evidence(
        {
            "reason_code": "AC01",
            "iso_reason_code": "AC01",
            "bank_reason": "Account closed",
            "decision_source": "BANK",
            "decision_time": "2026-10-02T10:00:00Z",
            "bank_reference": "BR-99",
            "evidence_id": "ev-1",
        }
    )
    d = rp.as_dict()
    assert d["bankReason"] == "Account closed"
    assert d["isoReasonCode"] == "AC01"
    assert d["rawEvidenceReference"] == "ev-1"


# ------------------------------------------------------ blocking localisation

def test_blocking_localisation():
    v = {
        "bankReceived": "PROVEN",
        "bankAccepted": "PROVEN",
        "settlementFinal": "PROVEN",
        "bankGlPosted": "UNOBSERVED",
        "customerLedgerPosted": "UNOBSERVED",
        "visible": "UNOBSERVED",
        "available": "UNOBSERVED",
        "spendable": "UNOBSERVED",
    }
    b = assurance.localise_blocking(v)
    assert b["lastAuthoritativeSuccessfulBoundary"] == "SETTLEMENT"
    assert b["firstFailedOrUnconfirmedBoundary"] == "BANK_CORE"


def test_blocking_localisation_refuted():
    v = {
        "bankReceived": "PROVEN",
        "bankAccepted": "REFUTED",
        "settlementFinal": "UNOBSERVED",
        "bankGlPosted": "UNOBSERVED",
        "customerLedgerPosted": "UNOBSERVED",
        "visible": "UNOBSERVED",
        "available": "UNOBSERVED",
        "spendable": "UNOBSERVED",
    }
    b = assurance.localise_blocking(v)
    assert b["firstFailedOrUnconfirmedBoundary"] == "BANK_POLICY_ENGINE"


# --------------------------------------------------------------- route safety

def test_route_mutation_detected():
    m = assurance.detect_route_mutation(
        {"bank": "SBZAZAJJ", "rail": "SAMOS_RTGS"},
        {"bank": "SBZAZAJJ", "rail": "PASA_EFT"},
    )
    assert m is not None and m["trigger"] == "KRPT.PTA.ROUTE_MUTATION"
    assert "rail" in m["changedFields"]
    assert assurance.detect_route_mutation(
        {"bank": "SBZAZAJJ"}, {"bank": "SBZAZAJJ"}
    ) is None


def test_failover_safe_pre_acceptance():
    """§64 test 17: technical failover is permitted only when NOT_ACCEPTED +
    NOT_SETTLED + NO_VALUE_MOVEMENT."""
    d = assurance.evaluate_failover(
        bank_accepted="REFUTED",
        settlement_final="UNOBSERVED",
        hold_state=None,
        value_movement=False,
    )
    assert d.permitted and d.outcome == "PERMITTED_TECHNICAL"


def test_failover_ambiguous_acceptance_never_resends():
    """§64 test 16: ambiguous acceptance → MANUAL_REVIEW, never auto-resend."""
    d = assurance.evaluate_failover(
        bank_accepted="UNOBSERVED",
        settlement_final="UNOBSERVED",
        hold_state=None,
        value_movement=False,
    )
    assert not d.permitted and d.outcome == "MANUAL_REVIEW"


def test_failover_never_evades_control_hold():
    """§64 test 18 (MUST be rejected): route-around on a legitimate control
    hold is blocked — failover is never a control-evasion path."""
    for hold in ("AML_REVIEW", "SANCTIONS_REVIEW", "LEGAL_HOLD", "FRAUD_REVIEW"):
        d = assurance.evaluate_failover(
            bank_accepted="UNOBSERVED",
            settlement_final="UNOBSERVED",
            hold_state=hold,
            value_movement=False,
        )
        assert not d.permitted
        assert d.outcome == "BLOCKED"
        assert "NO_ROUTE_EVASION" in d.reason


def test_failover_blocked_after_acceptance():
    d = assurance.evaluate_failover(
        bank_accepted="PROVEN",
        settlement_final="PROVEN",
        hold_state=None,
        value_movement=True,
    )
    assert not d.permitted and "DUPLICATE" in d.reason or "ACCEPTED" in d.reason


# ------------------------------------------- §64 test 19: false DELIVERY_FINAL

def test_false_delivery_final_event_rejected():
    """An internally-asserted 'delivery final' claim can never satisfy the
    vector — no bank evidence = no DELIVERY_FINAL regardless of labels."""
    ev = {
        "agent_observations": [],  # no bank channel evidence
        "payment_status_view": [
            {"payment_id": "sp1", "customer_visible": True, "funds_available": "NOT_EVIDENCED"}
        ],
    }
    r = evaluate_convergence(
        {"kore_id": "K-1", "uetr": "u-1", "finality_state": "DELIVERY_FINAL"},
        ev,
        DEFAULT,
    )
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL
    assert r.delivery_proof is None
    # delivery-final cannot be proven without recon legs
    assert r.vector["endToEndReconciled"] != "PROVEN"


# ------------------------------------------------------------- balance deltas

def test_balance_delta_corroborates_not_proves():
    stmts = [
        {
            "account": "ACC-1",
            "currency": "ZAR",
            "opening_balance": "100000",
            "closing_balance": "95000",
            "statement_id": "S1",
            "statement_date": "2026-10-02",
        }
    ]
    deltas = assurance.balance_deltas(stmts, direction="OUT", amount="5000")
    assert deltas[0].corroborates is True
    deltas2 = assurance.balance_deltas(stmts, direction="IN", amount="5000")
    assert deltas2[0].corroborates is False


# ------------------------------------------------- selective treatment stats

def _samples(latency, hold=0.0, n=10):
    return [
        {"settlementToDeliveryFinal": latency + i, "holdRate": hold}
        for i in range(n)
    ]


def test_cohort_comparison_flags_sustained_deviation():
    prot = _samples(400, n=10)          # protected cohort much slower
    base = _samples(100, n=20)          # baseline tighter
    out = assurance.cohort_comparison(prot, base)
    assert out["anomalies"]
    assert any(a["metric"] == "settlementToDeliveryFinal" for a in out["anomalies"])


def test_cohort_comparison_normal_when_similar():
    prot = _samples(100, n=10)
    base = _samples(100, n=20)
    out = assurance.cohort_comparison(prot, base)
    assert out["classification"] == "NORMAL"


def test_explanation_checklist_blocks_premature_escalation():
    """§29 — a plausible mundane explanation defers escalation."""
    res = assurance.explanation_checklist(
        {"metric": "settlementToDeliveryFinal"},
        {"bank_outage": "FNB RTGS degraded 10:00-10:30 UTC"},
    )
    assert res["escalate"] is False
    assert "BANK_OUTAGE" in res["plausibleAlternatives"]
    res2 = assurance.explanation_checklist({"metric": "x"}, {})
    assert res2["escalate"] is True


# -------------------------------------------------------------- case lifecycle

def test_case_lifecycle_forward_only():
    reg = CaseRegister()
    c = reg.open("PAY-9", protected_entity="PTA-BWM")
    assert c.state == "CASE_OPENED"
    assert c.transition("EVIDENCE_CAPTURED", actor="svc")
    assert not c.transition("CASE_OPENED", actor="svc")  # backwards — rejected
    assert c.transition("CASE_CLOSED", actor="svc")
    assert not c.transition("INVESTIGATING", actor="svc")  # closed is terminal


def test_case_idempotent_per_payment():
    reg = CaseRegister()
    a = reg.open("PAY-10")
    b = reg.open("PAY-10")
    assert a.case_id == b.case_id
