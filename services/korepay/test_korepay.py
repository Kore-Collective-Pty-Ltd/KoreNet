"""Tests for the KorePay domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    Mandate,
    Party,
    PayError,
    PaymentBatch,
    PaymentInstruction,
)
from money import Money

CID = "test-correlation"

DEBTOR = {"name": "Acme Ltd", "iban": "DE89370400440532013000", "bic": "DEUTDEFF"}
CREDITOR = {"name": "Beta GmbH", "iban": "NL91ABNA0417164300", "bic": "ABNANL2A"}

# A well-formed durable decision (payment-truth contract): accept_for_purpose
# carries scope/rule/evidence/decider/nextAction.
DECISION = {
    "verdict": "accept_for_purpose",
    "scope": "payment.settlement",
    "rule": "runbook-evidenced",
    "evidence": "SET-REF-EVIDENCE-1",
    "decider": "runbook-executor",
    "nextAction": "reconcile",
}


def eur(x: str) -> Money:
    return Money.of(x, "EUR")


def _debtor() -> Party:
    return Party.build(**DEBTOR)


def _creditor() -> Party:
    return Party.build(**CREDITOR)


# --------------------------------------------------------------------- Party


def test_party_build_validates_iban_and_bic():
    p = Party.build(name="X", iban="gb82 west 1234 5698 7654 32", bic="deutdeff")
    assert p.iban == "GB82WEST12345698765432"
    assert p.bic == "DEUTDEFF"


def test_party_bad_iban_raises():
    with pytest.raises(PayError):
        Party.build(name="X", iban="GB99WEST12345698765432")


def test_party_empty_name_raises():
    with pytest.raises(PayError):
        Party.build(name="  ", iban="DE89370400440532013000")


# --------------------------------------------------------------------- PaymentInstruction


def test_payment_full_lifecycle_propose_only():
    pi, _ = PaymentInstruction.initiate(
        debtor=_debtor(),
        creditor=_creditor(),
        amount=eur("100.00"),
        remittance_info="invoice 42",
        correlation_id=CID,
    )
    assert pi.state.value == "draft"
    assert pi.end_to_end_id  # defaults to aggregate id

    pi.validate(correlation_id=CID)
    assert pi.state.value == "validated"
    pi.approve(approver="ops", correlation_id=CID)
    assert pi.state.value == "approved"

    evt = pi.propose_settlement(runbook_id="RB-PAY-SETTLE-001", correlation_id=CID)
    assert pi.state.value == "settlement_proposed"
    assert evt.runbook_id == "RB-PAY-SETTLE-001"

    pi.mark_settled(
        settlement_reference="SET-1", decision=DECISION, correlation_id=CID
    )
    assert pi.state.value == "settled"


def test_payment_same_iban_raises():
    with pytest.raises(PayError):
        PaymentInstruction.initiate(
            debtor=_debtor(),
            creditor=_debtor(),
            amount=eur("1.00"),
            correlation_id=CID,
        )


def test_payment_negative_amount_raises():
    with pytest.raises(PayError):
        PaymentInstruction.initiate(
            debtor=_debtor(),
            creditor=_creditor(),
            amount=eur("-1.00"),
            correlation_id=CID,
        )


def test_payment_approve_requires_validation():
    pi, _ = PaymentInstruction.initiate(
        debtor=_debtor(), creditor=_creditor(), amount=eur("1.00"), correlation_id=CID
    )
    with pytest.raises(PayError):
        pi.approve(approver="ops", correlation_id=CID)


def test_payment_propose_requires_approval():
    pi, _ = PaymentInstruction.initiate(
        debtor=_debtor(), creditor=_creditor(), amount=eur("1.00"), correlation_id=CID
    )
    pi.validate(correlation_id=CID)
    with pytest.raises(PayError):
        pi.propose_settlement(runbook_id="RB-PAY-SETTLE-001", correlation_id=CID)


def test_payment_cannot_cancel_after_proposed():
    pi, _ = PaymentInstruction.initiate(
        debtor=_debtor(), creditor=_creditor(), amount=eur("1.00"), correlation_id=CID
    )
    pi.validate(correlation_id=CID)
    pi.approve(approver="ops", correlation_id=CID)
    pi.propose_settlement(runbook_id="RB-PAY-SETTLE-001", correlation_id=CID)
    with pytest.raises(PayError):
        pi.cancel(reason="too late", correlation_id=CID)


def test_payment_return_only_after_settled():
    pi, _ = PaymentInstruction.initiate(
        debtor=_debtor(), creditor=_creditor(), amount=eur("1.00"), correlation_id=CID
    )
    pi.validate(correlation_id=CID)
    pi.approve(approver="ops", correlation_id=CID)
    pi.propose_settlement(runbook_id="RB-PAY-SETTLE-001", correlation_id=CID)
    pi.mark_settled(
        settlement_reference="SET-1", decision=DECISION, correlation_id=CID
    )
    pi.return_payment(reason_code="AC04", reason="account closed", correlation_id=CID)
    assert pi.state.value == "returned"
    assert pi.reason_code == "AC04"


def test_payment_rehydrate_matches():
    pi, e0 = PaymentInstruction.initiate(
        debtor=_debtor(), creditor=_creditor(), amount=eur("100.00"), correlation_id=CID
    )
    e1 = pi.validate(correlation_id=CID)
    e2 = pi.approve(approver="ops", correlation_id=CID)
    rebuilt = PaymentInstruction.rehydrate(pi.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == pi.snapshot()


# --------------------------------------------------------------------- PaymentBatch


def test_batch_control_total_and_seal():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    b.add_instruction(instruction_id="i1", amount=eur("100.00"), correlation_id=CID)
    b.add_instruction(instruction_id="i2", amount=eur("250.50"), correlation_id=CID)
    assert b.count == 2
    assert b.control_total == eur("350.50")
    b.seal(correlation_id=CID)
    assert b.state.value == "sealed"


def test_batch_no_add_after_seal():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    b.add_instruction(instruction_id="i1", amount=eur("1.00"), correlation_id=CID)
    b.seal(correlation_id=CID)
    with pytest.raises(PayError):
        b.add_instruction(instruction_id="i2", amount=eur("1.00"), correlation_id=CID)


def test_batch_currency_mismatch_raises():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    with pytest.raises(PayError):
        b.add_instruction(
            instruction_id="i1", amount=Money.of("1.00", "USD"), correlation_id=CID
        )


def test_batch_no_duplicate_instruction():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    b.add_instruction(instruction_id="i1", amount=eur("1.00"), correlation_id=CID)
    with pytest.raises(PayError):
        b.add_instruction(instruction_id="i1", amount=eur("2.00"), correlation_id=CID)


def test_batch_cannot_seal_empty():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    with pytest.raises(PayError):
        b.seal(correlation_id=CID)


def test_batch_submission_is_gated():
    b, _ = PaymentBatch.open(name="payroll", currency="EUR", correlation_id=CID)
    b.add_instruction(instruction_id="i1", amount=eur("1.00"), correlation_id=CID)
    b.seal(correlation_id=CID)
    evt = b.propose_submission(runbook_id="RB-PAY-BATCH-SUBMIT-001", correlation_id=CID)
    assert b.state.value == "submission_proposed"
    assert evt.runbook_id == "RB-PAY-BATCH-SUBMIT-001"
    b.mark_submitted(
        submission_reference="SUB-1", decision=DECISION, correlation_id=CID
    )
    assert b.state.value == "submitted"


# --------------------------------------------------------------------- Mandate


def test_mandate_lifecycle():
    m, _ = Mandate.create(
        mandate_reference="MND-1",
        debtor=_debtor(),
        creditor_id="CRED-9",
        correlation_id=CID,
    )
    assert m.state.value == "active"
    m.suspend(reason="dispute", correlation_id=CID)
    assert m.state.value == "suspended"
    m.reactivate(correlation_id=CID)
    assert m.state.value == "active"
    m.revoke(reason="closed", correlation_id=CID)
    assert m.state.value == "revoked"


def test_mandate_bad_scheme_raises():
    with pytest.raises(PayError):
        Mandate.create(
            mandate_reference="MND-1",
            debtor=_debtor(),
            creditor_id="C",
            scheme="XYZ",
            correlation_id=CID,
        )


def test_mandate_propose_collection_gated():
    m, _ = Mandate.create(
        mandate_reference="MND-1",
        debtor=_debtor(),
        creditor_id="CRED-9",
        correlation_id=CID,
    )
    evt = m.propose_collection(
        eur("42.00"), runbook_id="RB-PAY-COLLECT-001", correlation_id=CID
    )
    assert evt.runbook_id == "RB-PAY-COLLECT-001"
    assert evt.amount == {"amount": "42.00", "currency": "EUR"}
    assert m.state.value == "active"  # collection does not change lifecycle


def test_mandate_collection_requires_active():
    m, _ = Mandate.create(
        mandate_reference="MND-1",
        debtor=_debtor(),
        creditor_id="CRED-9",
        correlation_id=CID,
    )
    m.suspend(reason="hold", correlation_id=CID)
    with pytest.raises(PayError):
        m.propose_collection(
            eur("1.00"), runbook_id="RB-PAY-COLLECT-001", correlation_id=CID
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    pi, evt = PaymentInstruction.initiate(
        debtor=_debtor(),
        creditor=_creditor(),
        amount=eur("100.00"),
        remittance_info="ref-9",
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.pay.payment_initiated.v1"
    assert env["source"] == "korepay"
    assert env["correlationId"] == CID
    # payload uses raw snake_case field names, not camelCase
    assert env["payload"]["remittance_info"] == "ref-9"
    assert env["payload"]["amount"] == {"amount": "100.00", "currency": "EUR"}
    assert env["payload"]["debtor"]["iban"] == "DE89370400440532013000"
