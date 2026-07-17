"""KoreCard domain aggregates — event-sourced tests (no stubs).

Run:
    cd services/korecard-issuing
    PYTHONPATH="$PWD" pytest test_cards.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from controls import AuthorizationContext, AuthorizationRequest  # noqa: E402
from domain import (AuthState, Authorization, Card, CardError, CardStatus,  # noqa: E402
                    Dispute, DisputeState)
from money import Money  # noqa: E402
from pan import is_luhn_valid  # noqa: E402


# --------------------------------------------------------------------------- Card

def _card() -> Card:
    card, _ = Card.request(cardholder="Ada Lovelace", currency="USD", bin="453212",
                           kore_id="KID-1", correlation_id="c")
    return card


def test_card_lifecycle_and_pan_never_stored():
    card = _card()
    assert card.status == CardStatus.REQUESTED
    card.issue(issue_date=date(2026, 7, 17), correlation_id="c")
    assert card.status == CardStatus.ISSUED
    # PAN generated + valid, exposed transiently, NOT in the snapshot/event payload
    assert card._issued_pan and is_luhn_valid(card._issued_pan)
    assert card.token.startswith("tok_")
    assert "pan" not in card.snapshot() and card._issued_pan not in str(card.snapshot())


def test_card_issue_event_has_no_pan():
    card = _card()
    evt = card.issue(issue_date=date(2026, 7, 17), correlation_id="c")
    payload = evt.envelope()["payload"]
    assert "token" in payload and "last4" in payload
    assert "pan" not in payload
    assert card._issued_pan not in str(payload)


def test_card_activate_freeze_unfreeze_close():
    card = _card()
    card.issue(issue_date=date(2026, 7, 17), correlation_id="c")
    card.activate(correlation_id="c")
    assert card.status == CardStatus.ACTIVE
    card.freeze(reason="lost", correlation_id="c")
    assert card.status == CardStatus.FROZEN
    card.unfreeze(correlation_id="c")
    assert card.status == CardStatus.ACTIVE
    card.close(reason="cardholder request", correlation_id="c")
    assert card.status == CardStatus.CLOSED
    with pytest.raises(CardError):
        card.activate(correlation_id="c")   # cannot activate a closed card


def test_card_invalid_transitions_raise():
    card = _card()
    with pytest.raises(CardError):
        card.activate(correlation_id="c")   # cannot activate before issue


def test_card_rehydration_matches():
    card = _card()
    events = [
        card.issue(issue_date=date(2026, 7, 17), correlation_id="c"),
        card.activate(correlation_id="c"),
        card.set_controls(controls={"per_transaction_limit": {"amount": "500.00",
                                                              "currency": "USD"}},
                          correlation_id="c"),
    ]
    _, genesis = Card.request(cardholder="Ada Lovelace", currency="USD", bin="453212",
                              kore_id="KID-1", correlation_id="c", aggregate_id=card.aggregate_id)
    rebuilt = Card.rehydrate(card.aggregate_id, [genesis] + events)
    assert rebuilt.snapshot() == card.snapshot()


# --------------------------------------------------------------------------- Authorization

def _active_card_with_controls() -> Card:
    card = _card()
    card.issue(issue_date=date(2026, 7, 17), correlation_id="c")
    card.activate(correlation_id="c")
    card.set_controls(controls={"per_transaction_limit": {"amount": "1000.00", "currency": "USD"},
                                "blocked_mccs": ["7995"]}, correlation_id="c")
    return card


def test_authorization_approve_then_capture_is_propose_only():
    card = _active_card_with_controls()
    req = AuthorizationRequest(amount=Money.of("100.00", "USD"), mcc="5411", country="US",
                               channel="pos")
    ctx = AuthorizationContext(card_status=card.status.value,
                               available_balance=Money.of("5000.00", "USD"),
                               daily_spent=Money.zero("USD"))
    auth, _, decision = Authorization.authorize(card_token=card.token,
                                                controls=card.spending_controls(),
                                                request=req, context=ctx, correlation_id="c")
    assert decision.approved and auth.state == AuthState.APPROVED
    auth.propose_capture(runbook_id="RB-CARD-CAPTURE-001", correlation_id="c")
    assert auth.state == AuthState.CAPTURE_PROPOSED
    assert not hasattr(auth, "capture") and not hasattr(auth, "settle")


def test_declined_authorization_cannot_capture():
    card = _active_card_with_controls()
    req = AuthorizationRequest(amount=Money.of("100.00", "USD"), mcc="7995", country="US",
                               channel="pos")   # blocked MCC
    ctx = AuthorizationContext(card_status=card.status.value,
                               available_balance=Money.of("5000.00", "USD"),
                               daily_spent=Money.zero("USD"))
    auth, _, decision = Authorization.authorize(card_token=card.token,
                                                controls=card.spending_controls(),
                                                request=req, context=ctx, correlation_id="c")
    assert not decision.approved and auth.state == AuthState.DECLINED
    with pytest.raises(CardError):
        auth.propose_capture(runbook_id="RB", correlation_id="c")


# --------------------------------------------------------------------------- Dispute

def test_dispute_lifecycle_cardholder_resolution_proposes_refund():
    dsp, _ = Dispute.open(authorization_id="auth-1", amount=Money.of("100.00", "USD"),
                          reason_code="fraud", correlation_id="c")
    assert dsp.state == DisputeState.OPEN
    dsp.submit_evidence(evidence="statement + police report", correlation_id="c")
    assert dsp.state == DisputeState.EVIDENCE_SUBMITTED
    evt = dsp.resolve(outcome="cardholder", refund_runbook_id="RB-CARD-REFUND-001",
                      correlation_id="c")
    assert dsp.state == DisputeState.RESOLVED_CARDHOLDER
    assert evt.refund_runbook_id == "RB-CARD-REFUND-001"
    with pytest.raises(CardError):
        dsp.resolve(outcome="merchant", correlation_id="c")   # already resolved


def test_dispute_merchant_resolution_has_no_refund():
    dsp, _ = Dispute.open(authorization_id="auth-2", amount=Money.of("50.00", "USD"),
                          reason_code="not_recognised", correlation_id="c")
    evt = dsp.resolve(outcome="merchant", refund_runbook_id="RB-CARD-REFUND-001",
                      correlation_id="c")
    assert dsp.state == DisputeState.RESOLVED_MERCHANT
    assert evt.refund_runbook_id == ""
