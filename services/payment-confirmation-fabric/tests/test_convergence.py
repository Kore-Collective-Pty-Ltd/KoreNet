"""Delivery convergence gate tests — OmegaFinal addendum §22 acceptance matrix.

Invariant under test: a payment cannot reach DELIVERY_FINAL unless every
required leg of the finality vector is PROVEN on authority-sufficient
evidence. Internal KoreNet state can never prove an external leg.
"""
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.


import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf.convergence import (  # noqa: E402
    ConvergenceState,
    DeliveryLeg,
    LegState,
    evaluate_convergence,
)
from pcf.profiles import PROFILES, profile_for_payment  # noqa: E402

PAYMENT = {
    "id": "9c0a1111-2222-3333-4444-555566667777",
    "kore_id": "CSRB-ALLOC-193",
    "uetr": "4e16f4e5-dd90-59e3-a990-a5fee01f07ba",
    "payee_bic": "SBZAZAJJ",
    "payer_account": "420929371",
    "payee_account": "10277185279",
    "finality_state": "INSTRUCTION_RECORDED",
}

DEFAULT = PROFILES["default"]

SETTLED = {
    "settlement_confirmations": [
        {
            "id": 1,
            "status": "CONFIRMED",
            "clearing_ref": "SAMOS-88213",
            "confirmed_at": "2026-10-02T10:00:00Z",
        }
    ]
}
GL_POSTED = {
    "posting_visibility": [
        {
            "id": 7,
            "source": "BANK_STATEMENT",
            "statement_ref": "STMT-20261002-1",
            "is_customer_visible": False,
            "available_balance_indicated": False,
            "last_checked_at": "2026-10-02T10:00:08Z",
        }
    ],
    "finality_records": [
        {
            "id": "f1",
            "gl_posted": True,
            "gl_posting_ref": "GL-9921",
            "gl_posted_at": "2026-10-02T10:00:08Z",
        }
    ],
}
CUST_CREDITED = {
    "statement_entries": [
        {
            "id": 5,
            "credit_debit": "C",
            "account": "10277185279",
            "account_servicer_reference": "BEN-CR-1",
            "value_date": "2026-10-02T10:00:14Z",
        }
    ]
}
VISIBLE = {
    "posting_visibility": [
        {
            "id": 7,
            "source": "BANK_STATEMENT",
            "statement_ref": "STMT-20261002-1",
            "is_customer_visible": True,
            "available_balance_indicated": False,
            "last_checked_at": "2026-10-02T10:00:21Z",
        }
    ],
    "payment_status_view": [
        {
            "payment_id": "sp1",
            "customer_visible": True,
            "funds_available": False,
            "refreshed_at": "2026-10-02T10:00:21Z",
        }
    ],
}
AVAILABLE = {
    "posting_visibility": [
        {
            "id": 7,
            "source": "BANK_STATEMENT",
            "statement_ref": "STMT-20261002-1",
            "is_customer_visible": True,
            "available_balance_indicated": True,
            "last_checked_at": "2026-10-02T10:00:24Z",
        }
    ],
    "payment_status_view": [
        {
            "payment_id": "sp1",
            "customer_visible": True,
            "funds_available": "NOT_EVIDENCED",
            "refreshed_at": "2026-10-02T10:00:24Z",
        }
    ],
}
BANK_ACK = {
    "bank_acks": [
        {
            "id": 21,
            "status": "ACCP",
            "ack_ref": "ACK-7712",
            "ack_at": "2026-10-02T09:59:50Z",
        }
    ]
}
RECONCILED = {
    "finality_records": [
        {
            "id": "f1",
            "reconciled": True,
            "reconciliation_ref": "RC-411",
            "reconciled_at": "2026-10-02T10:00:45Z",
        }
    ],
    "statement_entries": [
        {
            "id": 6,
            "credit_debit": "D",
            "account": "420929371",
            "account_servicer_reference": "SRC-DB-1",
            "value_date": "2026-10-02T10:00:40Z",
        }
    ],
}


def _merge(*evs):
    out = {}
    for e in evs:
        for k, v in e.items():
            out.setdefault(k, []).extend(v)
    return out


def _eval(ev):
    return evaluate_convergence(PAYMENT, ev, DEFAULT)


# ------------------------------------------------------------- §22 matrix ---

def test_settled_but_not_posted_is_not_delivery_final():
    r = _eval(SETTLED)
    assert r.vector["settlementFinal"] == "PROVEN"
    assert r.vector["bankGlPosted"] == "UNOBSERVED"
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL
    assert r.delivery_proof is None


def test_posted_but_not_customer_credited():
    r = _eval(_merge(SETTLED, GL_POSTED))
    assert r.vector["bankGlPosted"] == "PROVEN"
    assert r.vector["customerLedgerPosted"] == "UNOBSERVED"
    assert r.convergence_state == ConvergenceState.PARTIALLY_CONVERGED


def test_customer_credited_but_not_visible():
    r = _eval(_merge(SETTLED, GL_POSTED, CUST_CREDITED))
    assert r.vector["customerLedgerPosted"] == "PROVEN"
    assert r.vector["visible"] == "UNOBSERVED"
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL


def test_visible_but_held_never_spendable():
    ev = _merge(SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE)
    ev["posting_visibility"] = [
        dict(ev["posting_visibility"][0], hold_code="COMPLIANCE_REVIEW")
    ]
    ev["payment_status_view"] = [
        dict(ev["payment_status_view"][0], hold_code="COMPLIANCE_REVIEW")
    ]
    r = _eval(ev)
    assert r.vector["spendable"] in ("REFUTED", "UNOBSERVED")
    assert r.vector["spendable"] != "PROVEN"
    assert r.restricted["posted_restricted"] is True
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL


def test_visible_but_unavailable():
    r = _eval(_merge(SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE))
    assert r.vector["visible"] == "PROVEN"
    assert r.vector["available"] == "UNOBSERVED"
    assert r.vector["spendable"] != "PROVEN"
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL


def test_available_but_reconciliation_break():
    ev = _merge(SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE)
    ev["breaks"] = [{"id": 9, "created_at": "2026-10-02T10:01:00Z"}]
    r = _eval(ev)
    assert r.vector["endToEndReconciled"] == "REFUTED"
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL


def test_reconciled_with_open_break_is_violation():
    """RECONCILED asserted while a break is open = false convergence."""
    ev = _merge(
        BANK_ACK, SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE, RECONCILED
    )
    ev["breaks"] = [{"id": 9, "created_at": "2026-10-02T10:01:00Z"}]
    r = _eval(ev)
    assert r.vector["endToEndReconciled"] == "PROVEN"  # evidence present but conflicted
    rules = [v.rule for v in r.violations]
    assert "RECONCILED_WITH_OPEN_BREAK" in rules
    assert r.convergence_state == ConvergenceState.CONVERGENCE_EXCEPTION


def test_full_convergence_reaches_delivery_final():
    """All 11 legs proven on authority-sufficient evidence → DELIVERY_FINAL."""
    r = _eval(
        _merge(
            BANK_ACK, SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE, RECONCILED
        )
    )
    assert r.convergence_state == ConvergenceState.DELIVERY_FINAL
    assert all(v == "PROVEN" for v in r.vector.values())
    assert r.closed_outcome.value == "CLOSED_DELIVERED"
    proof = r.delivery_proof
    assert proof is not None
    assert proof["proofType"] == "PaymentDeliveryProof"
    assert len(proof["proofHash"]) == 64
    assert proof["uetr"] == PAYMENT["uetr"]
    # SLA segments measured between leg evidence timestamps
    seg = r.sla["segments"]["settlementFinal->deliveryFinal"]
    assert seg["seconds"] == 45.0


def test_no_evidence_is_pending_not_final():
    r = _eval({})
    assert r.convergence_state in (
        ConvergenceState.CONVERGENCE_PENDING,
        ConvergenceState.NOT_CONVERGED,
    )
    assert r.delivery_proof is None
    assert r.missing_evidence_requests


# ------------------------------------------------- anti-false-positive -----

def test_internal_rows_never_prove_external_legs():
    """canonical_payment/finality flags without refs are not bank truth."""
    r = evaluate_convergence(
        dict(PAYMENT, finality_state="SETTLED", reconciliation_status="MATCHED"),
        {},
        DEFAULT,
    )
    assert all(v != "PROVEN" for v in r.vector.values())
    assert r.convergence_state != ConvergenceState.DELIVERY_FINAL


def test_finality_flag_without_reference_is_derived_not_proof():
    """Bare finality boolean w/o evidence ref cannot satisfy the leg."""
    ev = {
        "finality_records": [
            {"id": "f2", "interbank_settled": True, "interbank_settlement_ref": None}
        ]
    }
    r = _eval(ev)
    assert r.vector["settlementFinal"] != "PROVEN"


def test_violation_available_under_hold():
    ev = _merge(SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE)
    ev["payment_status_view"] = [
        dict(ev["payment_status_view"][0], hold_code="LIEN-7")
    ]
    r = _eval(ev)
    rules = [v.rule for v in r.violations]
    assert "AVAILABLE_UNDER_HOLD" in rules
    assert r.convergence_state == ConvergenceState.CONVERGENCE_EXCEPTION
    assert r.closed_outcome.value == "CLOSED_EXCEPTION"


def test_unobservable_leg_is_not_required():
    """A bank with no spendability feed can still converge — the leg is
    UNAVAILABLE and excluded from the required vector (spec §17)."""
    from pcf.convergence import BankDeliveryFinalityProfile, LegPolicy

    profile = BankDeliveryFinalityProfile(
        bank_key="sparse",
        display_name="Sparse Bank",
        leg_policies={
            DeliveryLeg.SPENDABLE: LegPolicy(
                observable=False, note="no spendability feed"
            )
        },
    )
    ev = _merge(
        BANK_ACK, SETTLED, GL_POSTED, CUST_CREDITED, VISIBLE, AVAILABLE, RECONCILED
    )
    r = evaluate_convergence(PAYMENT, ev, profile)
    assert r.vector["spendable"] == "UNAVAILABLE"
    assert r.convergence_state == ConvergenceState.DELIVERY_FINAL


def test_missing_evidence_requests_are_observational_only():
    r = _eval(SETTLED)
    reqs = set(r.missing_evidence_requests)
    assert "GET_AVAILABLE_BALANCE" in reqs
    assert "GET_LEDGER_ENTRY" in reqs
    # vocabulary is strictly observational — no instruction verbs
    assert not any(w in reqs for w in ("SEND", "SUBMIT", "POST", "PAY"))


def test_profile_resolution_by_bic():
    p = profile_for_payment({"payee_bic": "SBZAZAJJ"})
    assert p.bank_key == "standardbank"
    p2 = profile_for_payment({"payee_bic": "FIRNZAJJ"})
    assert p2.bank_key == "fnb"
    p3 = profile_for_payment({"payee_bic": "XXXXXX99"})
    assert p3.bank_key == "default"
