"""HTTP surface tests for KorePay (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys
import uuid

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)

DEBTOR = {"name": "Acme Ltd", "iban": "DE89370400440532013000", "bic": "DEUTDEFF"}
CREDITOR = {"name": "Beta GmbH", "iban": "NL91ABNA0417164300", "bic": "ABNANL2A"}

# Well-formed durable decision (payment-truth contract).
DECISION = {
    "verdict": "accept_for_purpose",
    "scope": "payment.settlement",
    "rule": "runbook-evidenced",
    "evidence": "SET-REF-EVIDENCE-1",
    "decider": "runbook-executor",
    "nextAction": "reconcile",
}


def _recorded_decision(**overrides):
    """Record a durable outcome decision server-side; return its reference.

    mark_settled/mark_submitted reject caller-minted decisions — the caller
    must present ``{"decision_id": ...}`` of a decision recorded via
    POST /api/v1/outcome-decisions.
    """
    body = {
        "decision": "accept_for_purpose",
        "scope": "payment.settlement",
        "rule_id": "runbook-evidenced",
        "decider": "runbook-executor",
        "next_authorised_action": "reconcile",
        "evidence_ref": "SET-REF-EVIDENCE-1",
    }
    body.update(overrides)
    r = client.post("/api/v1/outcome-decisions", json=body)
    assert r.status_code == 200, r.text
    return {"decision_id": r.json()["decision_id"]}


def _eur(x: str) -> dict:
    return {"amount": x, "currency": "EUR"}


def _new_payment(amount: str = "100.00") -> str:
    # Unique end_to_end_id per instruction — identical instruction payloads
    # dedup to one payment by contract (payment id + instruction hash).
    r = client.post(
        "/api/v1/payments",
        json={
            "debtor": DEBTOR,
            "creditor": CREDITOR,
            "amount": _eur(amount),
            "end_to_end_id": f"E2E-{uuid.uuid4()}",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["instructionId"]


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korepay"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-PAY-SETTLE-001" in body["runbooks"]


# --------------------------------------------------------------------- payments


def test_initiate_payment_validates_iban():
    pid = _new_payment()
    body = client.get(f"/api/v1/payments/{pid}").json()
    assert body["state"] == "draft"
    assert body["debtor"]["iban"] == "DE89370400440532013000"


def test_initiate_bad_iban_rejected():
    r = client.post(
        "/api/v1/payments",
        json={
            "debtor": {"name": "X", "iban": "GB99WEST12345698765432"},
            "creditor": CREDITOR,
            "amount": _eur("1.00"),
        },
    )
    assert r.status_code == 400


def test_payment_settlement_flow_gated():
    pid = _new_payment()
    assert (
        client.post(f"/api/v1/payments/{pid}/validate").json()["state"] == "validated"
    )
    assert (
        client.post(f"/api/v1/payments/{pid}/approve", json={"approver": "ops"}).json()[
            "state"
        ]
        == "approved"
    )
    r = client.post(f"/api/v1/payments/{pid}/propose-settlement")
    body = r.json()
    assert body["state"] == "settlement_proposed"
    assert body["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-PAY-SETTLE-001"
    )
    r = client.post(
        f"/api/v1/payments/{pid}/settled",
        json={"settlement_reference": "SET-1", "decision": _recorded_decision()},
    )
    assert r.json()["state"] == "settled"


def test_payment_approve_before_validate_conflicts():
    pid = _new_payment()
    assert (
        client.post(
            f"/api/v1/payments/{pid}/approve", json={"approver": "ops"}
        ).status_code
        == 409
    )


def test_payment_return_flow():
    pid = _new_payment()
    client.post(f"/api/v1/payments/{pid}/validate")
    client.post(f"/api/v1/payments/{pid}/approve", json={"approver": "ops"})
    client.post(f"/api/v1/payments/{pid}/propose-settlement")
    client.post(
        f"/api/v1/payments/{pid}/settled",
        json={"settlement_reference": "S1", "decision": _recorded_decision()},
    )
    r = client.post(f"/api/v1/payments/{pid}/return", json={"reason_code": "AC04"})
    assert r.json()["state"] == "returned"
    assert r.json()["reasonCode"] == "AC04"


def test_payment_cancel():
    pid = _new_payment()
    assert (
        client.post(f"/api/v1/payments/{pid}/cancel", json={"reason": "dup"}).json()[
            "state"
        ]
        == "cancelled"
    )


def test_payment_audit_and_correlation_header():
    r = client.post(
        "/api/v1/payments",
        json={"debtor": DEBTOR, "creditor": CREDITOR, "amount": _eur("5.00")},
        headers={"X-Correlation-Id": "cid-xyz"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-xyz"
    pid = r.json()["instructionId"]
    events = client.get(f"/api/v1/payments/{pid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.pay.payment_initiated.v1"
    assert events[0]["correlationId"] == "cid-xyz"


def test_payment_not_found():
    assert client.get("/api/v1/payments/nope").status_code == 404


# ------------------------------------------------------- payment-truth (PY-ADOPT)


def test_initiate_idempotent_replay_returns_original():
    body = {
        "debtor": DEBTOR,
        "creditor": CREDITOR,
        "amount": _eur("9.00"),
        "end_to_end_id": "E2E-DUP-1",
    }
    r1 = client.post("/api/v1/payments", json=body)
    r2 = client.post("/api/v1/payments", json=body)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["instructionId"] == r2.json()["instructionId"]
    assert r2.json()["duplicate"] is True


def test_initiate_same_key_different_payload_conflicts():
    client.post(
        "/api/v1/payments",
        json={
            "debtor": DEBTOR,
            "creditor": CREDITOR,
            "amount": _eur("9.00"),
            "end_to_end_id": "E2E-DUP-2",
        },
    )
    r = client.post(
        "/api/v1/payments",
        json={
            "debtor": DEBTOR,
            "creditor": CREDITOR,
            "amount": _eur("10.00"),
            "end_to_end_id": "E2E-DUP-2",
        },
    )
    assert r.status_code == 409


def test_settled_requires_durable_decision():
    pid = _new_payment(amount="7.00")
    client.post(f"/api/v1/payments/{pid}/validate")
    client.post(f"/api/v1/payments/{pid}/approve", json={"approver": "ops"})
    client.post(f"/api/v1/payments/{pid}/propose-settlement")
    # No decision at all -> 422 (field required)
    r = client.post(
        f"/api/v1/payments/{pid}/settled", json={"settlement_reference": "S-1"}
    )
    assert r.status_code == 422
    # Ambiguous decision -> 409 fail-closed
    r = client.post(
        f"/api/v1/payments/{pid}/settled",
        json={
            "settlement_reference": "S-1",
            "decision": {"verdict": "accept_for_purpose"},
        },
    )
    assert r.status_code == 409
    # fail_closed verdict -> refused, reconciliation continues
    r = client.post(
        f"/api/v1/payments/{pid}/settled",
        json={
            "settlement_reference": "S-1",
            "decision": {"verdict": "fail_closed", "rule": "ambiguous evidence"},
        },
    )
    assert r.status_code == 409
    # Valid accept_for_purpose decision -> settled, credit fact NOT_EVIDENCED
    r = client.post(
        f"/api/v1/payments/{pid}/settled",
        json={"settlement_reference": "S-1", "decision": _recorded_decision()},
    )
    assert r.json()["state"] == "settled"
    assert r.json()["outcomeFacts"]["credit"]["status"] == "EVIDENCED"
    assert r.json()["settlementDecision"]["decider"] == "runbook-executor"


# --------------------------------------------------------------------- batches


def test_batch_lifecycle_gated():
    r = client.post("/api/v1/batches", json={"name": "payroll", "currency": "EUR"})
    bid = r.json()["batchId"]
    client.post(
        f"/api/v1/batches/{bid}/instructions",
        json={"instruction_id": "i1", "amount": _eur("100.00")},
    )
    r = client.post(
        f"/api/v1/batches/{bid}/instructions",
        json={"instruction_id": "i2", "amount": _eur("50.00")},
    )
    assert r.json()["controlTotal"] == _eur("150.00")
    assert r.json()["count"] == 2

    assert client.post(f"/api/v1/batches/{bid}/seal").json()["state"] == "sealed"
    r = client.post(f"/api/v1/batches/{bid}/propose-submission")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-PAY-BATCH-SUBMIT-001"
    r = client.post(
        f"/api/v1/batches/{bid}/submitted",
        json={
            "submission_reference": "SUB-1",
            "decision": _recorded_decision(scope="payment.batch_submission"),
        },
    )
    assert r.json()["state"] == "submitted"


def test_batch_currency_mismatch_conflicts():
    r = client.post("/api/v1/batches", json={"name": "b", "currency": "EUR"})
    bid = r.json()["batchId"]
    r = client.post(
        f"/api/v1/batches/{bid}/instructions",
        json={"instruction_id": "i1", "amount": {"amount": "1.00", "currency": "USD"}},
    )
    assert r.status_code == 409


# --------------------------------------------------------------------- mandates


def test_mandate_lifecycle_and_collection_gated():
    r = client.post(
        "/api/v1/mandates",
        json={"mandate_reference": "MND-1", "debtor": DEBTOR, "creditor_id": "C9"},
    )
    assert r.status_code == 200
    mid = r.json()["mandateId"]
    assert r.json()["state"] == "active"

    r = client.post(
        f"/api/v1/mandates/{mid}/propose-collection", json={"amount": _eur("42.00")}
    )
    body = r.json()
    assert body["gatedExecution"]["runbookId"] == "RB-PAY-COLLECT-001"
    assert body["state"] == "active"

    assert (
        client.post(f"/api/v1/mandates/{mid}/suspend", json={"reason": "hold"}).json()[
            "state"
        ]
        == "suspended"
    )
    # collection blocked while suspended
    assert (
        client.post(
            f"/api/v1/mandates/{mid}/propose-collection", json={"amount": _eur("1.00")}
        ).status_code
        == 409
    )
    assert client.post(f"/api/v1/mandates/{mid}/reactivate").json()["state"] == "active"
    assert (
        client.post(f"/api/v1/mandates/{mid}/revoke", json={"reason": "closed"}).json()[
            "state"
        ]
        == "revoked"
    )


def test_mandate_bad_iban_rejected():
    r = client.post(
        "/api/v1/mandates",
        json={
            "mandate_reference": "MND-2",
            "debtor": {"name": "X", "iban": "GB99WEST12345698765432"},
            "creditor_id": "C9",
        },
    )
    assert r.status_code == 400
