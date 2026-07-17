"""HTTP surface tests for KoreBilling (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korebilling"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-BILLING-CHARGE-001" in body["runbooks"]
    assert "RB-BILLING-REFUND-001" in body["runbooks"]


# --------------------------------------------------------------------- subscriptions


def test_subscription_create_and_preview():
    r = client.post(
        "/api/v1/subscriptions",
        json={
            "customer_id": "c1",
            "plan_id": "pro",
            "unit_price": _usd("100.00"),
            "quantity": 2,
            "tax_rate": "0.20",
            "discount_rate": "0.10",
        },
    )
    assert r.status_code == 200
    sid = r.json()["subscriptionId"]
    r = client.get(f"/api/v1/subscriptions/{sid}/charge-preview")
    assert r.json()["total"] == _usd("216.00")


def test_subscription_trial_activate():
    r = client.post(
        "/api/v1/subscriptions",
        json={
            "customer_id": "c1",
            "plan_id": "pro",
            "unit_price": _usd("10.00"),
            "trial": True,
        },
    )
    sid = r.json()["subscriptionId"]
    assert r.json()["state"] == "trial"
    assert (
        client.post(f"/api/v1/subscriptions/{sid}/activate").json()["state"] == "active"
    )


def test_subscription_bad_discount_rejected():
    r = client.post(
        "/api/v1/subscriptions",
        json={
            "customer_id": "c1",
            "plan_id": "pro",
            "unit_price": _usd("10.00"),
            "discount_rate": "2",
        },
    )
    assert r.status_code == 400


def test_subscription_lifecycle():
    r = client.post(
        "/api/v1/subscriptions",
        json={"customer_id": "c1", "plan_id": "pro", "unit_price": _usd("10.00")},
    )
    sid = r.json()["subscriptionId"]
    assert (
        client.post(
            f"/api/v1/subscriptions/{sid}/suspend", json={"reason": "x"}
        ).json()["state"]
        == "past_due"
    )
    assert (
        client.post(f"/api/v1/subscriptions/{sid}/reactivate").json()["state"]
        == "active"
    )
    assert (
        client.post(
            f"/api/v1/subscriptions/{sid}/cancel", json={"reason": "churn"}
        ).json()["state"]
        == "cancelled"
    )


# --------------------------------------------------------------------- invoices


def test_invoice_lifecycle_gated():
    r = client.post(
        "/api/v1/invoices",
        json={
            "customer_id": "c1",
            "currency": "USD",
            "tax_rate": "0.20",
            "discount_rate": "0.10",
        },
    )
    iid = r.json()["invoiceId"]
    client.post(
        f"/api/v1/invoices/{iid}/lines",
        json={"description": "Widgets", "unit_price": _usd("50.00"), "quantity": "2"},
    )
    client.post(
        f"/api/v1/invoices/{iid}/lines",
        json={"description": "Setup", "unit_price": _usd("100.00"), "quantity": "1"},
    )
    r = client.post(f"/api/v1/invoices/{iid}/issue")
    body = r.json()
    assert body["state"] == "issued"
    assert body["total"] == _usd("216.00")

    r = client.post(f"/api/v1/invoices/{iid}/propose-charge")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-BILLING-CHARGE-001"
    )
    r = client.post(f"/api/v1/invoices/{iid}/paid", json={"payment_reference": "PAY-1"})
    assert r.json()["state"] == "paid"


def test_invoice_empty_issue_conflicts():
    r = client.post("/api/v1/invoices", json={"customer_id": "c1", "currency": "USD"})
    iid = r.json()["invoiceId"]
    assert client.post(f"/api/v1/invoices/{iid}/issue").status_code == 409


def test_invoice_charge_before_issue_conflicts():
    r = client.post("/api/v1/invoices", json={"customer_id": "c1", "currency": "USD"})
    iid = r.json()["invoiceId"]
    client.post(
        f"/api/v1/invoices/{iid}/lines",
        json={"description": "X", "unit_price": _usd("1.00"), "quantity": "1"},
    )
    assert client.post(f"/api/v1/invoices/{iid}/propose-charge").status_code == 409


def test_invoice_audit_and_correlation_header():
    r = client.post(
        "/api/v1/invoices",
        json={"customer_id": "c1", "currency": "USD"},
        headers={"X-Correlation-Id": "cid-inv"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-inv"
    iid = r.json()["invoiceId"]
    events = client.get(f"/api/v1/invoices/{iid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.billing.invoice_created.v1"
    assert events[0]["correlationId"] == "cid-inv"


# --------------------------------------------------------------------- credit notes


def test_credit_note_lifecycle_gated():
    r = client.post(
        "/api/v1/credit-notes",
        json={"invoice_id": "inv-1", "amount": _usd("50.00"), "reason": "overcharge"},
    )
    assert r.status_code == 200
    cnid = r.json()["creditNoteId"]
    assert client.post(f"/api/v1/credit-notes/{cnid}/issue").json()["state"] == "issued"
    r = client.post(f"/api/v1/credit-notes/{cnid}/propose-refund")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-BILLING-REFUND-001"
    assert (
        client.post(f"/api/v1/credit-notes/{cnid}/apply").json()["state"] == "applied"
    )


def test_credit_note_refund_before_issue_conflicts():
    r = client.post(
        "/api/v1/credit-notes",
        json={"invoice_id": "inv-1", "amount": _usd("50.00")},
    )
    cnid = r.json()["creditNoteId"]
    assert client.post(f"/api/v1/credit-notes/{cnid}/propose-refund").status_code == 409


def test_credit_note_not_found():
    assert client.get("/api/v1/credit-notes/nope").status_code == 404
