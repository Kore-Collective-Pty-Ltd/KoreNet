"""KoreLend — HTTP integration tests (FastAPI TestClient).

Run:
    cd services/korelend-platform
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["executionMode"] == "propose-only"


def test_deposit_flow_over_http_is_propose_only():
    r = client.post(
        "/api/v1/deposits",
        json={
            "holder": "Ada Lovelace",
            "principal": {"amount": "100000.00", "currency": "USD"},
            "annual_rate_bps": 500,
            "term_days": 365,
            "start_date": "2026-01-01",
        },
    )
    assert r.status_code == 200, r.text
    dep_id = r.json()["deposit"]["aggregateId"]

    acc = client.post(f"/api/v1/deposits/{dep_id}/accrue", json={"as_of": "2026-01-31"})
    assert acc.status_code == 200, acc.text
    assert acc.json()["accruedThisPeriod"]["amount"] == "410.95"

    client.post(f"/api/v1/deposits/{dep_id}/accrue", json={"as_of": "2027-01-01"})
    mat = client.post(f"/api/v1/deposits/{dep_id}/mature", json={"as_of": "2027-01-01"})
    assert mat.status_code == 200, mat.text
    body = mat.json()
    assert body["deposit"]["state"] == "matured"
    assert body["deposit"]["maturityValue"]["amount"] == "104999.99"
    assert body["gatedExecution"]["confirmationPhrase"].startswith(
        "CONFIRM RUNBOOK EXECUTION:"
    )


def test_loan_flow_over_http_is_propose_only():
    r = client.post(
        "/api/v1/loans",
        json={
            "borrower": "Grace Hopper",
            "principal": {"amount": "120000.00", "currency": "USD"},
            "annual_rate_bps": 900,
            "term_months": 60,
            "gross_monthly_income": {"amount": "15000.00", "currency": "USD"},
            "existing_monthly_debt": {"amount": "1000.00", "currency": "USD"},
            "credit_score": 740,
            "collateral_value": {"amount": "200000.00", "currency": "USD"},
        },
    )
    assert r.status_code == 200, r.text
    loan_id = r.json()["loan"]["aggregateId"]

    uw = client.post(f"/api/v1/loans/{loan_id}/underwrite", json={})
    assert uw.status_code == 200, uw.text
    assert uw.json()["approved"] is True

    sch = client.get(f"/api/v1/loans/{loan_id}/schedule").json()["schedule"]
    assert sch["installments"][-1]["closingBalance"]["amount"] == "0.00"
    assert len(sch["installments"]) == 60

    dis = client.post(f"/api/v1/loans/{loan_id}/propose-disbursement")
    assert dis.status_code == 200, dis.text
    body = dis.json()
    assert body["loan"]["state"] == "disbursement_proposed"
    assert body["gatedExecution"]["confirmationPhrase"].startswith(
        "CONFIRM RUNBOOK EXECUTION:"
    )


def test_declined_loan_cannot_disburse_over_http():
    r = client.post(
        "/api/v1/loans",
        json={
            "borrower": "X",
            "principal": {"amount": "100000.00", "currency": "USD"},
            "annual_rate_bps": 1600,
            "term_months": 12,
            "gross_monthly_income": {"amount": "2500.00", "currency": "USD"},
            "existing_monthly_debt": {"amount": "1500.00", "currency": "USD"},
            "credit_score": 520,
            "collateral_value": {"amount": "100000.00", "currency": "USD"},
        },
    )
    loan_id = r.json()["loan"]["aggregateId"]
    uw = client.post(f"/api/v1/loans/{loan_id}/underwrite", json={})
    assert uw.json()["approved"] is False
    assert (
        client.post(f"/api/v1/loans/{loan_id}/propose-disbursement").status_code == 409
    )


def test_underwrite_custom_policy_over_http():
    r = client.post(
        "/api/v1/loans",
        json={
            "borrower": "Y",
            "principal": {"amount": "100000.00", "currency": "USD"},
            "annual_rate_bps": 800,
            "term_months": 60,
            "gross_monthly_income": {"amount": "20000.00", "currency": "USD"},
            "existing_monthly_debt": {"amount": "0.00", "currency": "USD"},
            "credit_score": 800,
        },
    )
    loan_id = r.json()["loan"]["aggregateId"]
    uw = client.post(
        f"/api/v1/loans/{loan_id}/underwrite",
        json={"max_principal": {"amount": "50000.00", "currency": "USD"}},
    )
    assert uw.json()["approved"] is False
    assert any(
        d["code"] == "OVER_MAX_PRINCIPAL" for d in uw.json()["decision"]["declines"]
    )


def test_unknown_ids_return_404():
    assert client.get("/api/v1/deposits/nope").status_code == 404
    assert client.get("/api/v1/loans/nope").status_code == 404
