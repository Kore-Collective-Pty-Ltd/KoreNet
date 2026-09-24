"""KoreTradeX — HTTP integration tests (FastAPI TestClient).

Run:
    cd services/koretradex-platform
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
os.environ["KORENET_JWT_SECRET"] = "koretradex-unit-test-secret"

import jwt  # noqa: E402
from app import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(app)
now = datetime.now(timezone.utc)
operator_token = jwt.encode(
    {
        "sub": "operator-test",
        "email": "operator@korenet.cloud",
        "roles": ["trading_operator"],
        "role": "trading_operator",
        "iss": "korenet-admin-portal",
        "aud": "korenet-admin",
        "iat": now,
        "exp": now + timedelta(minutes=10),
    },
    os.environ["KORENET_JWT_SECRET"],
    algorithm="HS256",
)
client.headers.update({"Authorization": f"Bearer {operator_token}"})


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    ready = client.get("/readyz").json()
    assert ready["executionMode"] == "operator-workflow"
    assert ready["financialSettlementMode"] == "approval-gated"
    assert ready["persistence"] == {"backend": "memory", "durable": False}
    assert ready["eventBus"] == {"ready": True}


def test_mutations_require_a_verified_trading_operator():
    request = {
        "name": "Exporter Ltd",
        "country": "ZA",
        "kore_id": "KID-OPERATOR-AUTH",
    }
    unauthenticated = TestClient(app).post("/api/v1/counterparties", json=request)
    assert unauthenticated.status_code == 401
    assert unauthenticated.json()["error"] == "AUTH_REQUIRED"

    user_token = jwt.encode(
        {
            "sub": "ordinary-user",
            "roles": ["user"],
            "role": "user",
            "iss": "korenet-admin-portal",
            "aud": "korenet-admin",
            "iat": now,
            "exp": now + timedelta(minutes=10),
        },
        os.environ["KORENET_JWT_SECRET"],
        algorithm="HS256",
    )
    forbidden = TestClient(app).post(
        "/api/v1/counterparties",
        json=request,
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "AUTH_FORBIDDEN"

    protected_read = TestClient(app).get("/api/v1/counterparties")
    assert protected_read.status_code == 401


def test_ecosystem_control_center_is_capability_grounded_and_propose_only():
    page = client.get("/control-center")
    assert page.status_code == 200
    assert "KoreTradeX Trade Finance Control Center" in page.text

    overview = client.get(
        "/api/ecosystem-control/overview",
        headers={"X-Correlation-Id": "trade-control-test"},
    ).json()
    assert overview["correlationId"] == "trade-control-test"
    assert overview["executionMode"] == "observe-and-propose-only"
    assert overview["governance"]["financialExecution"] == "PROHIBITED"
    assert overview["governance"]["runbookRegistration"] == "MISSING"
    assert all(
        capability["status"] == "AVAILABLE"
        for capability in overview["localCapabilities"]
    )

    product_fabric = client.get("/api/ecosystem-control/product-fabric").json()
    assert product_fabric["schema"] == "korenet.omegafinal-product-fabric/v1"
    assert product_fabric["portal"]["key"] == "koretradex"
    assert len(product_fabric["products"]) == 14

    gaps = client.get("/api/ecosystem-control/gaps").json()
    assert gaps["gaps"] == []
    assert len(gaps["peerGaps"]) == 4

    invalid = client.post(
        "/api/ecosystem-control/autoheal/proposals", json={"signals": []}
    )
    assert invalid.status_code == 400

    proposal = client.post(
        "/api/ecosystem-control/autoheal/proposals",
        json={
            "signals": [
                {"component": "kcm2", "status": "DEGRADED", "detail": "probe failed"}
            ]
        },
    ).json()
    assert proposal["executionMode"] == "propose-only"
    assert proposal["executed"] is False
    assert proposal["status"] == "BLOCKED_RUNBOOK_NOT_REGISTERED"
    assert proposal["runbookRegistered"] is False
    assert proposal["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")


def test_letter_of_credit_flow_over_http():
    r = client.post(
        "/api/v1/letters-of-credit",
        json={
            "applicant": "Importer Co",
            "beneficiary": "Exporter Ltd",
            "issuing_bank": "KoreBank",
            "amount": {"amount": "100000.00", "currency": "USD"},
            "expiry_date": "2026-12-31",
            "latest_shipment_date": "2026-12-10",
            "required_documents": ["Commercial Invoice", "Bill of Lading"],
            "tolerance_pct": 5,
        },
    )
    assert r.status_code == 200, r.text
    lc_id = r.json()["letterOfCredit"]["aggregateId"]

    assert client.post(f"/api/v1/letters-of-credit/{lc_id}/issue").status_code == 200
    pr = client.post(f"/api/v1/letters-of-credit/{lc_id}/present", json={
        "presentation_date": "2026-12-15", "shipment_date": "2026-12-05",
        "drawn_amount": {"amount": "100000.00", "currency": "USD"},
        "documents": [{"doc_type": "Commercial Invoice"}, {"doc_type": "Bill of Lading"}],
        "partial_shipment": False})
    assert pr.status_code == 200, pr.text

    ex = client.post(f"/api/v1/letters-of-credit/{lc_id}/examine",
                     json={"examination_date": "2026-12-16"})
    assert ex.status_code == 200 and ex.json()["compliant"] is True

    pay = client.post(f"/api/v1/letters-of-credit/{lc_id}/propose-payment")
    assert pay.status_code == 200, pay.text
    body = pay.json()
    assert body["letterOfCredit"]["state"] == "payment_proposed"
    assert body["gatedExecution"]["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")

    trail = client.get(f"/api/v1/letters-of-credit/{lc_id}/audit").json()["events"]
    assert [e["eventType"] for e in trail] == [
        "korenet.trade.lc_drafted.v1", "korenet.trade.lc_issued.v1",
        "korenet.trade.documents_presented.v1", "korenet.trade.lc_examined.v1",
        "korenet.trade.lc_payment_proposed.v1"]


def test_discrepant_lc_cannot_be_paid_over_http():
    r = client.post("/api/v1/letters-of-credit", json={
        "applicant": "Importer Co", "beneficiary": "Exporter Ltd", "issuing_bank": "KoreBank",
        "amount": {"amount": "100000.00", "currency": "USD"},
        "expiry_date": "2026-12-31", "latest_shipment_date": "2026-12-10",
        "required_documents": ["Commercial Invoice", "Bill of Lading"]})
    lc_id = r.json()["letterOfCredit"]["aggregateId"]
    client.post(f"/api/v1/letters-of-credit/{lc_id}/issue")
    client.post(f"/api/v1/letters-of-credit/{lc_id}/present", json={
        "presentation_date": "2026-12-15", "shipment_date": "2026-12-05",
        "drawn_amount": {"amount": "100000.00", "currency": "USD"},
        "documents": [{"doc_type": "Commercial Invoice"}]})  # missing BoL
    ex = client.post(f"/api/v1/letters-of-credit/{lc_id}/examine",
                     json={"examination_date": "2026-12-16"})
    assert ex.json()["compliant"] is False
    assert client.post(f"/api/v1/letters-of-credit/{lc_id}/propose-payment").status_code == 409


def test_invoice_finance_over_http_is_propose_only():
    r = client.post("/api/v1/invoices", json={
        "seller": "Exporter Ltd", "debtor": "Importer Co",
        "face_amount": {"amount": "50000.00", "currency": "USD"},
        "issue_date": "2026-06-01", "due_date": "2026-09-01", "program": "receivables"})
    assert r.status_code == 200, r.text
    inv_id = r.json()["invoice"]["aggregateId"]
    client.post(f"/api/v1/invoices/{inv_id}/verify")
    fin = client.post(f"/api/v1/invoices/{inv_id}/propose-finance", json={
        "as_of": "2026-07-01", "advance_rate_bps": 8000, "discount_rate_bps": 1000})
    assert fin.status_code == 200, fin.text
    body = fin.json()
    assert body["invoice"]["state"] == "finance_proposed"
    assert body["quote"]["advance"]["amount"] == "40000.00"
    assert body["gatedExecution"]["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")


def test_counterparty_assess_and_limit_over_http():
    r = client.post("/api/v1/counterparties",
                    json={"name": "Exporter Ltd", "country": "ZA", "kore_id": "KID-1"})
    cp_id = r.json()["counterparty"]["aggregateId"]
    a = client.post(f"/api/v1/counterparties/{cp_id}/assess", json={"features": {
        "country_risk": 20, "years_trading": 12, "on_time_payment_rate": 0.97,
        "leverage_ratio": 1.2, "current_ratio": 1.8, "disputes_last_12m": 0}})
    assert a.status_code == 200, a.text
    assert 0 <= a.json()["counterparty"]["score"] <= 100

    client.post(f"/api/v1/counterparties/{cp_id}/limit",
                json={"amount": "100000.00", "currency": "USD"})
    e = client.post(f"/api/v1/counterparties/{cp_id}/exposure",
                    json={"amount": "120000.00", "currency": "USD"})
    assert e.json()["overLimit"] is True
