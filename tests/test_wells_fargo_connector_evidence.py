from types import SimpleNamespace

import pytest

from korenet_infrastructure.banking_rails import base
from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.wells_fargo_connector import (
    WellsFargoConnector,
)
from korenet_infrastructure.middleware import event_bus_singleton


@pytest.mark.parametrize("http_status", [200, 202, 503, 0])
def test_unverified_submission_is_indeterminate_and_never_fabricates_evidence(
    monkeypatch, http_status
):
    state = {"outcome": None, "posts": 0}
    events = []

    def claim_or_none(guard, payment_id, instruction, *, channel):
        status = "proceed" if state["outcome"] is None else "indeterminate"
        return SimpleNamespace(status=status, detail=""), None

    def finish_leg(guard, payment_id, instruction, outcome, detail=""):
        state["outcome"] = outcome

    idem = SimpleNamespace(
        new_payment_guard=lambda: object(),
        claim_or_none=claim_or_none,
        finish_leg=finish_leg,
        STATUS_REJECTED="rejected",
        STATUS_ACKNOWLEDGED="acknowledged",
        STATUS_INDETERMINATE="indeterminate",
    )
    monkeypatch.setattr(base, "_connector_idempotency", lambda: idem)
    monkeypatch.setattr(
        event_bus_singleton,
        "_publish",
        lambda topic, event: events.append((topic, event)) or True,
    )
    connector = WellsFargoConnector()

    def post(url, payload, **kwargs):
        state["posts"] += 1
        assert payload["reference"] == "customer-reference"
        return {
            "ok": 200 <= http_status < 300,
            "status_code": http_status,
            "body": "unverified",
        }

    monkeypatch.setattr(connector, "_http_post", post)
    request = PaymentRequest(
        kore_id="test-operation",
        uetr="test-correlation",
        amount=100,
        currency="USD",
        sender_bic="WFBIUS6S",
        beneficiary_account="test-account",
        beneficiary_bic="CHASUS33",
        payment_reference="customer-reference",
        rail_type=BankingRailType.ACH,
    )

    result = connector.initiate_payment(request)
    retry = connector.initiate_payment(request)

    assert result.status == PaymentStatus.FAILED
    assert result.rail_status == "OUTCOME_UNKNOWN"
    assert result.error_code == "WF_OUTCOME_UNKNOWN"
    assert not result.rail_payment_id
    assert not result.rail_reference
    assert not result.confirmation_number
    assert not result.settlement_date
    assert not result.bank_slip_available
    assert state == {"outcome": "indeterminate", "posts": 1}
    assert retry.error_code == "IDEMPOTENT_BLOCKED"
    assert events[0][0] == "korenet-payment-errors"
    assert events[0][1]["correlationId"] == request.uetr
    assert "test-account" not in str(events)


def test_outcome_reports_event_publication_failure(monkeypatch):
    monkeypatch.setattr(event_bus_singleton, "_publish", lambda *_: False)
    connector = WellsFargoConnector()
    monkeypatch.setattr(
        connector,
        "_http_post",
        lambda *args, **kwargs: {"ok": True, "status_code": 200, "body": ""},
    )
    request = PaymentRequest(
        kore_id="test-operation",
        uetr="test-correlation",
        amount=100,
        currency="USD",
        sender_bic="WFBIUS6S",
        beneficiary_account="test-account",
        beneficiary_bic="CHASUS33",
        rail_type=BankingRailType.ACH,
    )

    token = base._RAIL_INITIATE_ACTIVE.set(True)
    try:
        result = connector.initiate_payment(request)
    finally:
        base._RAIL_INITIATE_ACTIVE.reset(token)

    assert result.error_code == "WF_OUTCOME_UNKNOWN"
    assert "publication failed" in result.error_message
