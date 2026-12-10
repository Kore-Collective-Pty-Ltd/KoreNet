"""Tests for services/shared/payment_truth.py — settlement-truth controls.

Covers: internal credit fail-closed, instructed vs uninstructed vault
classification, independent evidence facts + partial leg outcome, dedupe
across retry/callback/failover, decision-ledger scoping, and ambiguous
(timeout/indeterminate) outcomes that must never trigger a resubmit.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import payment_truth as pt  # noqa: E402

FIXED = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)


def _clock():
    return FIXED


# --------------------------------------------------------------------------- #
# EvidenceClass / FactLedger — internal credit fails closed                    #
# --------------------------------------------------------------------------- #
def test_beneficiary_credit_rejected_without_authenticated_evidence():
    """An internal credit assertion (no authenticated evidence) fails closed."""
    ledger = pt.FactLedger(clock=_clock)
    ledger.register_payment("PAY-1", amount="100.00", currency="USD")
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-1",
            pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref="INT-LEDGER-POSTING-1",
            source="korenet_internal_ledger",
            authenticated=False,  # internal assertion, not authenticated proof
            amount="100.00",
            currency="USD",
        )
    assert not ledger.beneficiary_credited("PAY-1")


def test_beneficiary_credit_rejected_for_unregistered_payment():
    """No instructed expectation => nothing to match => fail closed."""
    ledger = pt.FactLedger(clock=_clock)
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-GHOST",
            pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref="BANK-STMT-9",
            source="Standard Bank",
            authenticated=True,
            amount="50.00",
            currency="USD",
        )


def test_beneficiary_credit_rejected_on_amount_or_currency_mismatch():
    ledger = pt.FactLedger(clock=_clock)
    ledger.register_payment("PAY-2", amount="100.00", currency="USD")
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-2",
            pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref="MT910-1",
            source="Standard Bank",
            authenticated=True,
            amount="99.00",  # short-paid — not the instructed amount
            currency="USD",
        )
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-2",
            pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref="MT910-2",
            source="Standard Bank",
            authenticated=True,
            amount="100.00",
            currency="ZAR",  # wrong currency
        )
    assert not ledger.beneficiary_credited("PAY-2")


def test_beneficiary_credit_accepts_matching_authenticated_evidence():
    ledger = pt.FactLedger(clock=_clock)
    ledger.register_payment("PAY-3", amount="250.50", currency="EUR")
    fact = ledger.record_fact(
        "PAY-3",
        pt.EvidenceClass.BENEFICIARY_CREDIT,
        evidence_ref="CAMT054-LINE-77",
        source="Beneficiary Bank",
        authenticated=True,
        amount="250.50",
        currency="EUR",
        channel="camt.054",
    )
    assert fact.fact_id.startswith("KID-FACT-")
    assert ledger.beneficiary_credited("PAY-3")


# --------------------------------------------------------------------------- #
# Evidence class independence + END_TO_END gating                             #
# --------------------------------------------------------------------------- #
def test_evidence_classes_are_independent():
    """A transport ACK is not settlement; settlement is not beneficiary credit."""
    ledger = pt.FactLedger(clock=_clock)
    ledger.register_payment("PAY-4", amount="10.00", currency="USD")
    ledger.record_fact(
        "PAY-4",
        pt.EvidenceClass.TRANSPORT_ACK,
        evidence_ref="SWIFT-ACK-1",
        source="SWIFT",
    )
    ledger.record_fact(
        "PAY-4",
        pt.EvidenceClass.RAIL_SETTLEMENT,
        evidence_ref="RTGS-SET-1",
        source="SAMOS",
    )
    assert ledger.has_fact("PAY-4", pt.EvidenceClass.TRANSPORT_ACK)
    assert ledger.has_fact("PAY-4", pt.EvidenceClass.RAIL_SETTLEMENT)
    # Two upstream facts recorded — still NO destination posting and NO credit.
    assert not ledger.has_fact("PAY-4", pt.EvidenceClass.DESTINATION_POSTING)
    assert not ledger.beneficiary_credited("PAY-4")


def test_end_to_end_rejected_from_transport_evidence_alone():
    ledger = pt.FactLedger(clock=_clock)
    ledger.register_payment("PAY-5", amount="10.00", currency="USD")
    ledger.record_fact(
        "PAY-5", pt.EvidenceClass.TRANSPORT_ACK,
        evidence_ref="ACK-1", source="SWIFT",
    )
    ledger.record_fact(
        "PAY-5", pt.EvidenceClass.RAIL_SETTLEMENT,
        evidence_ref="SET-1", source="SAMOS",
    )
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-5", pt.EvidenceClass.END_TO_END,
            evidence_ref="E2E-CLAIM-1", source="korenet_orchestrator",
        )


def test_internal_decision_id_never_beneficiary_credit_evidence():
    """A decision record id is an internal opinion, never credit evidence."""
    ledger = pt.FactLedger(clock=_clock)
    log = pt.OutcomeDecisionLog(clock=_clock)
    dec = log.record(
        decision=pt.DECISION_ACCEPT_FOR_PURPOSE,
        scope="payment:PAY-6:liquidity",
        rule_id="R1",
        rule_version="1",
        decider="liquidity-agent",
        next_authorised_action="submit",
        evidence_ref="POOL-EV-1",
    )
    assert dec.decision_id.startswith("KID-IOD-")
    ledger.register_payment("PAY-6", amount="10.00", currency="USD")
    with pytest.raises(pt.EvidenceRejected):
        ledger.record_fact(
            "PAY-6",
            pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref=dec.decision_id,  # internal decision, not a bank stmt
            source="korenet_internal",
            authenticated=True,
            amount="10.00",
            currency="USD",
        )


# --------------------------------------------------------------------------- #
# BeneficiaryDestinationGuard — instructed vs uninstructed vault              #
# --------------------------------------------------------------------------- #
def _instruction(**kw) -> pt.PaymentInstruction:
    base = dict(
        payment_id="PAY-V1",
        beneficiary_account="ACC-BENE-001",
        amount=Decimal("100.00"),
        currency="USD",
    )
    base.update(kw)
    return pt.PaymentInstruction(**base)


def test_beneficiary_credit_classification():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    out = guard.classify(_instruction(), delivered_to="ACC-BENE-001")
    assert out.outcome == pt.OUTCOME_BENEFICIARY_CREDITED


def test_intermediate_classification():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    for token in ("", "intermediate", "in_transit", "indeterminate"):
        out = guard.classify(_instruction(), delivered_to=token)
        assert out.outcome == pt.OUTCOME_INTERMEDIATE


def test_vault_delivery_instructed():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    instr = _instruction(final_destination="vault:DRAGON-7")
    out = guard.classify(instr, delivered_to="vault:DRAGON-7")
    assert out.outcome == pt.OUTCOME_VAULT_INSTRUCTED


def test_vault_delivery_violation_when_not_instructed():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    # Instruction names the beneficiary account; value went to a vault anyway.
    out = guard.classify(_instruction(), delivered_to="vault:DRAGON-7")
    assert out.outcome == pt.OUTCOME_VAULT_VIOLATION


def test_vault_delivery_violation_wrong_vault():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    instr = _instruction(final_destination="vault:DRAGON-7")
    out = guard.classify(instr, delivered_to="vault:OTHER-9")
    assert out.outcome == pt.OUTCOME_VAULT_VIOLATION


def test_authorised_amendment_makes_vault_instructed():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    instr = _instruction(
        amendments=[
            pt.DestinationAmendment(
                destination="vault:DRAGON-7",
                authorised=True,
                authorised_by="Bryan Maiden",
                ref="AMD-1",
            )
        ]
    )
    out = guard.classify(instr, delivered_to="vault:DRAGON-7")
    assert out.outcome == pt.OUTCOME_VAULT_INSTRUCTED


def test_unauthorised_amendment_is_never_honoured():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    instr = _instruction(
        amendments=[
            pt.DestinationAmendment(
                destination="vault:DRAGON-7",
                authorised=False,  # not authorised — must not take effect
                authorised_by="",
                ref="AMD-ROGUE",
            )
        ]
    )
    # Effective destination stays the beneficiary account => vault = violation.
    assert instr.effective_destination() == "ACC-BENE-001"
    out = guard.classify(instr, delivered_to="vault:DRAGON-7")
    assert out.outcome == pt.OUTCOME_VAULT_VIOLATION


def test_delivery_to_unnamed_account_fails_closed():
    guard = pt.BeneficiaryDestinationGuard(clock=_clock)
    with pytest.raises(pt.DestinationViolation):
        guard.classify(_instruction(), delivered_to="ACC-SOMEONE-ELSE")


# --------------------------------------------------------------------------- #
# AtomicLegLedger — dual-fact partial + indeterminate outcomes                #
# --------------------------------------------------------------------------- #
def test_partial_outcome_when_one_leg_settles():
    ledger = pt.AtomicLegLedger(clock=_clock)
    debit = ledger.open_leg("PAY-L1", "debit_leg")
    ledger.open_leg("PAY-L1", "vault_delivery_leg")
    ledger.transition(debit.leg_id, pt.LegState.SETTLED, evidence_ref="LEDGER-POST-1")
    assert ledger.payment_outcome("PAY-L1") == "partial"


def test_settled_requires_evidence_ref():
    ledger = pt.AtomicLegLedger(clock=_clock)
    leg = ledger.open_leg("PAY-L2", "rail_leg")
    with pytest.raises(pt.PaymentTruthError):
        ledger.transition(leg.leg_id, pt.LegState.SETTLED)  # no evidence_ref
    # Leg remains SUBMITTED — no finality was claimed.
    assert ledger.leg(leg.leg_id).state == pt.LegState.SUBMITTED


def test_reversed_requires_evidence_ref():
    ledger = pt.AtomicLegLedger(clock=_clock)
    leg = ledger.open_leg("PAY-L3", "rail_leg")
    ledger.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="SET-1")
    with pytest.raises(pt.PaymentTruthError):
        ledger.transition(leg.leg_id, pt.LegState.REVERSED)  # no evidence_ref
    rec = ledger.transition(
        leg.leg_id, pt.LegState.REVERSED, evidence_ref="REVERSAL-MSG-1"
    )
    assert rec.state == pt.LegState.REVERSED
    assert ledger.payment_outcome("PAY-L3") == "reversed"


def test_dual_fact_partial_indeterminate_and_complete():
    ledger = pt.AtomicLegLedger(clock=_clock)
    l1 = ledger.open_leg("PAY-L4", "debit_leg")
    l2 = ledger.open_leg("PAY-L4", "delivery_leg")
    ledger.transition(l1.leg_id, pt.LegState.SETTLED, evidence_ref="SET-A")
    ledger.transition(l2.leg_id, pt.LegState.INDETERMINATE)  # timeout/unknown
    assert ledger.payment_outcome("PAY-L4") == "indeterminate"
    # Indeterminate is not terminal: resolves later with evidence.
    ledger.transition(l2.leg_id, pt.LegState.SETTLED, evidence_ref="SET-B")
    assert ledger.payment_outcome("PAY-L4") == "complete"


# --------------------------------------------------------------------------- #
# PaymentDedupe — retry / callback / failover                                 #
# --------------------------------------------------------------------------- #
def _instr() -> dict:
    return {
        "payment_id": "PAY-D1",
        "debtor": "ACC-SRC-1",
        "creditor": "ACC-BENE-001",
        "amount": "100.00",
        "currency": "USD",
        "rail": "SWIFT_GPI",
    }


def test_dedupe_across_retry_and_callback():
    dedupe = pt.PaymentDedupe(clock=_clock)
    ih = pt.instruction_digest(_instr())
    first = dedupe.check("PAY-D1", ih, channel="submit")
    assert not first.duplicate
    retry = dedupe.check("PAY-D1", ih, channel="retry")
    assert retry.duplicate and retry.attempts == 2
    cb = dedupe.check("PAY-D1", ih, channel="callback")
    assert cb.duplicate and cb.attempts == 3
    assert set(cb.channels) == {"submit", "retry", "callback"}


def test_dedupe_survives_failover_to_new_instance():
    """A failover peer sharing the store sees the same dedupe state."""
    store = pt.InMemoryDedupeStore()
    primary = pt.PaymentDedupe(store, clock=_clock)
    ih = pt.instruction_digest(_instr())
    assert not primary.check("PAY-D1", ih, channel="submit").duplicate
    # Failover: a NEW PaymentDedupe on the SAME store must not resubmit.
    secondary = pt.PaymentDedupe(store, clock=_clock)
    resubmit = secondary.check("PAY-D1", ih, channel="failover")
    assert resubmit.duplicate


def test_dedupe_survives_failover_via_jsonl_store(tmp_path):
    path = str(tmp_path / "dedupe.jsonl")
    ih = pt.instruction_digest(_instr())
    primary = pt.PaymentDedupe(pt.JsonlDedupeStore(path), clock=_clock)
    assert not primary.check("PAY-D1", ih, channel="submit").duplicate
    secondary = pt.PaymentDedupe(pt.JsonlDedupeStore(path), clock=_clock)
    assert secondary.check("PAY-D1", ih, channel="failover").duplicate


def test_dedupe_same_payment_different_instruction_conflicts():
    dedupe = pt.PaymentDedupe(clock=_clock)
    dedupe.check("PAY-D1", pt.instruction_digest(_instr()), channel="submit")
    mutated = dict(_instr(), amount="999.00")  # same id, tampered amount
    with pytest.raises(pt.DedupeConflict):
        dedupe.check("PAY-D1", pt.instruction_digest(mutated), channel="retry")


def test_instruction_digest_is_deterministic():
    a = pt.instruction_digest({"x": 1, "y": 2})
    b = pt.instruction_digest({"y": 2, "x": 1})  # key order independent
    assert a == b and len(a) == 64


# --------------------------------------------------------------------------- #
# InternalOutcomeDecision — scope and authority                               #
# --------------------------------------------------------------------------- #
def _accept(scope: str, decider: str = "ops-commander", ref: str = "EV-1") -> dict:
    return dict(
        decision=pt.DECISION_ACCEPT_FOR_PURPOSE,
        scope=scope,
        rule_id="R-ACCEPT-1",
        rule_version="2",
        decider=decider,
        next_authorised_action="proceed",
        evidence_ref=ref,
    )


def test_require_decision_defaults_fail_closed_when_absent():
    log = pt.OutcomeDecisionLog(clock=_clock)
    dec = log.require_decision("payment:P1:release")
    assert dec.decision == pt.DECISION_FAIL_CLOSED
    assert dec.next_authorised_action  # always names a next authorised action


def test_decision_is_scoped_never_bleeds_across_scopes():
    log = pt.OutcomeDecisionLog(clock=_clock)
    log.record(**_accept("payment:P1:release"))
    # Different scope => fail-closed default, not the recorded acceptance.
    dec = log.require_decision("payment:P2:release")
    assert dec.decision == pt.DECISION_FAIL_CLOSED
    same = log.require_decision("payment:P1:release")
    assert same.decision == pt.DECISION_ACCEPT_FOR_PURPOSE


def test_authorised_deciders_filter():
    log = pt.OutcomeDecisionLog(clock=_clock)
    log.record(**_accept("payment:P1:release", decider="rogue-agent"))
    dec = log.require_decision(
        "payment:P1:release", authorised_deciders=["ops-commander"]
    )
    assert dec.decision == pt.DECISION_FAIL_CLOSED  # authority absent


def test_conflicting_decisions_yield_fail_closed():
    log = pt.OutcomeDecisionLog(clock=_clock)
    log.record(**_accept("payment:P1:release"))
    log.record(
        decision=pt.DECISION_FAIL_CLOSED,
        scope="payment:P1:release",
        rule_id="R-RISK-9",
        rule_version="1",
        decider="risk-officer",
        next_authorised_action="hold",
    )
    dec = log.require_decision("payment:P1:release")
    assert dec.decision == pt.DECISION_FAIL_CLOSED  # ambiguous authority


def test_accept_for_purpose_requires_evidence_ref():
    log = pt.OutcomeDecisionLog(clock=_clock)
    with pytest.raises(pt.PaymentTruthError):
        log.record(
            decision=pt.DECISION_ACCEPT_FOR_PURPOSE,
            scope="payment:P1:release",
            rule_id="R1",
            rule_version="1",
            decider="ops",
            next_authorised_action="proceed",
            evidence_ref="",  # nothing to accept on
        )


# --------------------------------------------------------------------------- #
# Ambiguous timeout — no silent resubmit                                      #
# --------------------------------------------------------------------------- #
def test_ambiguous_timeout_indeterminate_and_no_resubmit():
    """Timeout after submit => leg indeterminate + dedupe blocks resubmission.

    The honest answer to an ambiguous outcome is to expose it and hold, never
    to silently fire the payment a second time.
    """
    legs = pt.AtomicLegLedger(clock=_clock)
    dedupe = pt.PaymentDedupe(clock=_clock)
    ih = pt.instruction_digest(_instr())

    # First submission is not a duplicate — proceeds.
    assert not dedupe.check("PAY-D1", ih, channel="submit").duplicate
    leg = legs.open_leg("PAY-D1", "rail_leg")
    legs.transition(leg.leg_id, pt.LegState.ACKNOWLEDGED, evidence_ref="ACK-1")

    # Timeout: outcome unknown => indeterminate, NOT failed, NOT settled.
    legs.transition(leg.leg_id, pt.LegState.INDETERMINATE)
    assert legs.payment_outcome("PAY-D1") == "indeterminate"

    # Any resubmit path (retry / failover) is a duplicate — do not resubmit.
    assert dedupe.check("PAY-D1", ih, channel="retry").duplicate
    assert dedupe.check("PAY-D1", ih, channel="failover").duplicate


def test_indeterminate_cannot_claim_settled_without_evidence():
    legs = pt.AtomicLegLedger(clock=_clock)
    leg = legs.open_leg("PAY-Z1", "rail_leg")
    legs.transition(leg.leg_id, pt.LegState.INDETERMINATE)
    with pytest.raises(pt.PaymentTruthError):
        legs.transition(leg.leg_id, pt.LegState.SETTLED)  # still no evidence
    # With genuine evidence it resolves.
    legs.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="CAMT054-9")
    assert legs.leg(leg.leg_id).state == pt.LegState.SETTLED


# --------------------------------------------------------------------------- #
# Execution posture                                                           #
# --------------------------------------------------------------------------- #
def test_live_posture_required_for_money_moving_flows():
    assert pt.require_live_posture("production") == "live"
    for mode in ("simulation", "dry_run", "shadow", "replay"):
        with pytest.raises(pt.ExecutionPostureError):
            pt.require_live_posture(mode, flow="settlement")
    with pytest.raises(pt.ExecutionPostureError):
        pt.require_live_posture("")  # ambiguous => fail closed
