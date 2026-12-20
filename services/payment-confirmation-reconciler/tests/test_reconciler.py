"""Unit tests for the pure reconciliation engine — classification + fail-closed."""

from __future__ import annotations

from pcr.config import Settings
from pcr.models import ConfirmationEvidence, ConfirmationStatus, PendingPayment
from pcr.reconciler import classify, reconcile, resolve_confirmation_request

from .conftest import FakeSources


def test_classify_confirmed_with_real_evidence():
    payment = PendingPayment(uetr="U1", age_minutes=5)
    ev = ConfirmationEvidence(uetr="U1", bank_reference="ACSR-123", source="MT910")
    assert (
        classify(payment, ev, escalate_after_minutes=30) == ConfirmationStatus.CONFIRMED
    )


def test_classify_pending_within_window():
    payment = PendingPayment(uetr="U1", age_minutes=5)
    assert (
        classify(payment, None, escalate_after_minutes=30) == ConfirmationStatus.PENDING
    )


def test_classify_unconfirmed_past_window():
    payment = PendingPayment(uetr="U1", age_minutes=45)
    assert (
        classify(payment, None, escalate_after_minutes=30)
        == ConfirmationStatus.UNCONFIRMED
    )


def test_evidence_without_reference_is_not_confirmed():
    # An evidence object must carry a real bank_reference to count as confirmed.
    payment = PendingPayment(uetr="U1", age_minutes=45)
    ev = ConfirmationEvidence(uetr="U1", bank_reference="", source="x")
    assert (
        classify(payment, ev, escalate_after_minutes=30)
        == ConfirmationStatus.UNCONFIRMED
    )


def test_reconcile_counts_and_escalations():
    pending = [
        PendingPayment(uetr="CONF", age_minutes=5),
        PendingPayment(uetr="PEND", age_minutes=5),
        PendingPayment(uetr="DROP", age_minutes=90),
    ]
    evidence = {
        "CONF": ConfirmationEvidence(
            uetr="CONF", bank_reference="REF-1", source="gpi:ACCC"
        )
    }
    sources = FakeSources(pending=pending, evidence=evidence)
    escalated = []
    result = reconcile(
        sources,
        Settings(),
        correlation_id="cid-1",
        on_escalate=lambda o: escalated.append(o.uetr),
    )
    assert result.scanned == 3
    assert result.confirmed == 1
    assert result.pending == 1
    assert result.escalated == 1
    assert escalated == ["DROP"]


def test_resolve_confirmation_request_not_found():
    sources = FakeSources()
    outcome = resolve_confirmation_request(
        "UNKNOWN", sources, Settings(), correlation_id="cid-2"
    )
    assert outcome.status == ConfirmationStatus.NOT_FOUND
    assert outcome.bank_reference is None


def test_resolve_confirmation_request_confirmed():
    sources = FakeSources(
        evidence={
            "U9": ConfirmationEvidence(
                uetr="U9", bank_reference="INWARD-REF-9", source="camt.054"
            )
        }
    )
    outcome = resolve_confirmation_request(
        "U9", sources, Settings(), correlation_id="cid-3"
    )
    assert outcome.status == ConfirmationStatus.CONFIRMED
    assert outcome.bank_reference == "INWARD-REF-9"
    assert outcome.evidence_source == "camt.054"


def test_no_fabrication_when_pending_but_unconfirmed():
    sources = FakeSources(pending=[PendingPayment(uetr="P1", age_minutes=90)])
    outcome = resolve_confirmation_request(
        "P1", sources, Settings(), correlation_id="cid-4"
    )
    assert outcome.status == ConfirmationStatus.UNCONFIRMED
    assert outcome.bank_reference is None


def test_same_bank_gl_posted_is_confirmed_by_internal_posting():
    # Owner-approved rule (2026-12-06): same-bank book transfers are confirmed
    # by the internal ledger posting — no external rail evidence exists for them.
    payment = PendingPayment(
        uetr="SB1",
        age_minutes=90,
        sender_bic="ABNANL2A",
        beneficiary_bic="abnanl2a",  # case-insensitive match
        gl_posted=True,
        posted_at="2026-12-06T00:00:00Z",
        settlement_reference="STTL-1",
    )
    assert (
        classify(payment, None, escalate_after_minutes=30)
        == ConfirmationStatus.CONFIRMED
    )


def test_same_bank_not_yet_posted_is_not_confirmed():
    payment = PendingPayment(
        uetr="SB2",
        age_minutes=90,
        sender_bic="ABNANL2A",
        beneficiary_bic="ABNANL2A",
        gl_posted=False,
    )
    assert (
        classify(payment, None, escalate_after_minutes=30)
        == ConfirmationStatus.UNCONFIRMED
    )


def test_cross_bank_gl_posted_alone_is_not_confirmed():
    # The internal-posting rule must never leak into cross-bank routes: an
    # interbank payment still requires genuine external evidence.
    payment = PendingPayment(
        uetr="XB1",
        age_minutes=90,
        sender_bic="ABNANL2A",
        beneficiary_bic="FTSBDEFA",
        gl_posted=True,
    )
    assert (
        classify(payment, None, escalate_after_minutes=30)
        == ConfirmationStatus.UNCONFIRMED
    )


def test_same_bank_missing_bic_is_not_confirmed():
    payment = PendingPayment(
        uetr="SB3",
        age_minutes=90,
        sender_bic=None,
        beneficiary_bic="ABNANL2A",
        gl_posted=True,
    )
    assert (
        classify(payment, None, escalate_after_minutes=30)
        == ConfirmationStatus.UNCONFIRMED
    )


def test_same_bank_outcome_is_honestly_labelled():
    from pcr.reconciler import build_outcome

    payment = PendingPayment(
        uetr="SB4",
        age_minutes=90,
        sender_bic="ABNANL2A",
        beneficiary_bic="ABNANL2A",
        gl_posted=True,
        settlement_reference="STTL-9",
    )
    outcome = build_outcome(
        payment,
        ConfirmationStatus.CONFIRMED,
        correlation_id="c-1",
        evidence=None,
        lick_key=None,
    )
    # Never masquerades as bank evidence: no fabricated bank reference, and the
    # source/class are honestly internal.
    assert outcome.bank_reference is None
    assert outcome.evidence_source == "INTERNAL_LEDGER_POSTING"
    assert outcome.canonical_evidence_class == "destination_posting"
