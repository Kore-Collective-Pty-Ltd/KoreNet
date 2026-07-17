"""KoreReg — HTTP API tests (FastAPI TestClient, no stubs)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
LEI_A = "7LTWFZYICNSX8D621K86"
LEI_B = "549300ABCDEFGH123439"
LEI_C = "529900T8BM49AURSDO55"


def _usd(a):
    return {"amount": a, "currency": "USD"}


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"
    assert "RB-REG-SUBMIT-001" in r["runbooks"]


def test_report_lifecycle():
    d = client.post(
        "/api/v1/reports",
        json={
            "reporting_entity_lei": LEI_A,
            "buyer_lei": LEI_B,
            "seller_lei": LEI_C,
            "instrument_id": "US0378331005",
            "quantity": "1000",
            "price": _usd("187.50"),
            "trade_datetime": "2026-07-15T09:30:00Z",
            "venue": "XNAS",
        },
    )
    assert d.status_code == 200
    rid = d.json()["reportId"]
    assert client.post(f"/api/v1/reports/{rid}/validate").json()["state"] == "validated"
    sub = client.post(
        f"/api/v1/reports/{rid}/propose-submission", json={"regime": "MiFIR"}
    ).json()
    assert sub["state"] == "submission_proposed"
    assert (
        sub["gatedExecution"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-REG-SUBMIT-001"
    )
    assert (
        client.post(
            f"/api/v1/reports/{rid}/acknowledge", json={"regulator_reference": "FCA-1"}
        ).json()["state"]
        == "acknowledged"
    )
    assert len(client.get(f"/api/v1/reports/{rid}/audit").json()["events"]) == 4


def test_report_bad_lei_400():
    assert (
        client.post(
            "/api/v1/reports",
            json={
                "reporting_entity_lei": LEI_A,
                "buyer_lei": "7LTWFZYICNSX8D621K87",
                "seller_lei": LEI_C,
                "instrument_id": "X",
                "quantity": "1",
                "price": _usd("1.00"),
                "trade_datetime": "2026-07-15T09:30:00Z",
            },
        ).status_code
        == 400
    )


def test_submission_requires_validated_409():
    rid = client.post(
        "/api/v1/reports",
        json={
            "reporting_entity_lei": LEI_A,
            "buyer_lei": LEI_B,
            "seller_lei": LEI_C,
            "instrument_id": "X",
            "quantity": "1",
            "price": _usd("1.00"),
            "trade_datetime": "2026-07-15T09:30:00Z",
        },
    ).json()["reportId"]
    assert (
        client.post(f"/api/v1/reports/{rid}/propose-submission", json={}).status_code
        == 409
    )


def test_sar_lifecycle():
    sid = client.post(
        "/api/v1/sars",
        json={
            "subject": "Acme Ltd",
            "activity_type": "structuring",
            "amount": _usd("250000.00"),
            "narrative": "multiple sub-threshold deposits",
        },
    ).json()["sarId"]
    assert client.post(f"/api/v1/sars/{sid}/review").json()["state"] == "under_review"
    filed = client.post(
        f"/api/v1/sars/{sid}/propose-filing", json={"fiu": "FinCEN"}
    ).json()
    assert filed["state"] == "filing_proposed"
    assert filed["gatedExecution"]["runbookId"] == "RB-REG-SAR-FILE-001"
    assert (
        client.post(f"/api/v1/sars/{sid}/close", json={"reason": "filed"}).json()[
            "state"
        ]
        == "closed"
    )


def test_obligation_period_end_due_date():
    oid = client.post(
        "/api/v1/obligations",
        json={
            "name": "EMIR",
            "frequency": "daily",
            "jurisdiction": "EU",
            "lag_business_days": 1,
        },
    ).json()["obligationId"]
    snap = client.post(
        f"/api/v1/obligations/{oid}/period-end", json={"period_end": "2026-07-15"}
    ).json()
    assert snap["lastDueDate"] == "2026-07-16"


def test_obligation_bad_frequency_400():
    assert (
        client.post(
            "/api/v1/obligations",
            json={
                "name": "X",
                "frequency": "hourly",
                "jurisdiction": "US",
                "lag_business_days": 0,
            },
        ).status_code
        == 400
    )


def test_not_found():
    assert client.get("/api/v1/reports/nope").status_code == 404
    assert client.get("/api/v1/sars/nope").status_code == 404
    assert client.get("/api/v1/obligations/nope").status_code == 404
