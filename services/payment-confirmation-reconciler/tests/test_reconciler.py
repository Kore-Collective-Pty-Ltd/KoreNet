"""Unit tests for the pure reconciliation engine — classification + fail-closed."""

from __future__ import annotations

from pcr.config import Settings
from pcr.models import (
    NON_SUCCESS,
    ConfirmationEvidence,
    ConfirmationStatus,
    PendingPayment,
)
from pcr.reconciler import classify, reconcile, resolve_confirmation_request

from .conftest import FakeSources


def test_classify_confirmed_with_real_evidence():
    payment = PendingPayment(uetr="U1", age_minutes=5)
    ev = ConfirmationEvidence(uetr="U1", bank_reference="ACSR-123", source="MT910")
    assert (
        classify(payment, ev, escalate_after_minutes=30) == ConfirmationStatus.CONFIRMED
    )


def test_classify_self_asserted_when_reference_is_our_own():
    payment = PendingPayment(uetr="U1", age_minutes=5)
    ev = ConfirmationEvidence(
        uetr="U1",
        bank_reference="SREF-20250416-000240",
        source="pg.settlement_transactions",
        bank_sourced=False,
    )
    assert (
        classify(payment, ev, escalate_after_minutes=30)
        == ConfirmationStatus.SELF_ASSERTED
    )


def test_self_asserted_is_never_a_success():
    assert ConfirmationStatus.SELF_ASSERTED in NON_SUCCESS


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


def test_reconcile_counts_self_asserted_apart_and_emits_no_confirmation():
    pending = [
        PendingPayment(uetr="BANK", age_minutes=5),
        PendingPayment(uetr="OURS", age_minutes=5),
    ]
    evidence = {
        "BANK": ConfirmationEvidence(
            uetr="BANK", bank_reference="INWARD-1", source="MT910"
        ),
        "OURS": ConfirmationEvidence(
            uetr="OURS",
            bank_reference="PASA-BATCH-EPR-RB-EMP-001",
            source="pg.settlement_transactions",
            bank_sourced=False,
        ),
    }
    confirmed: list[str] = []
    escalated: list[str] = []
    result = reconcile(
        FakeSources(pending=pending, evidence=evidence),
        Settings(),
        correlation_id="cid-sa",
        on_confirmed=lambda o: confirmed.append(o.uetr),
        on_escalate=lambda o: escalated.append(o.uetr),
    )
    assert (result.confirmed, result.self_asserted) == (1, 1)
    assert result.pending == 0
    # No ConfirmationCaptured for a reference we wrote, and no new escalation either.
    assert confirmed == ["BANK"]
    assert escalated == []
    assert result.to_dict()["selfAsserted"] == 1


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


def test_resolve_confirmation_request_does_not_confirm_our_own_reference():
    # A bank asking us to confirm must not be handed our own reference as if it
    # were theirs.
    sources = FakeSources(
        evidence={
            "U8": ConfirmationEvidence(
                uetr="U8",
                bank_reference="SREF-20250416-000240",
                source="pg.settlement_transactions",
                bank_sourced=False,
            )
        }
    )
    outcome = resolve_confirmation_request(
        "U8", sources, Settings(), correlation_id="cid-3b"
    )
    assert outcome.status == ConfirmationStatus.SELF_ASSERTED
    assert outcome.is_success is False
    assert outcome.detail == "reference is our own record, not a bank confirmation"


def test_no_fabrication_when_pending_but_unconfirmed():
    sources = FakeSources(pending=[PendingPayment(uetr="P1", age_minutes=90)])
    outcome = resolve_confirmation_request(
        "P1", sources, Settings(), correlation_id="cid-4"
    )
    assert outcome.status == ConfirmationStatus.UNCONFIRMED
    assert outcome.bank_reference is None
