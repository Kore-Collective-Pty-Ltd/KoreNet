"""HTTP surface tests for KoreTax (FastAPI TestClient)."""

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
    assert client.get("/healthz").json()["service"] == "koretax"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-TAX-FILE-001" in body["runbooks"]
    assert "RB-TAX-REMIT-001" in body["runbooks"]


# --------------------------------------------------------------------- regimes


def test_regime_rates_activate_compute():
    r = client.post(
        "/api/v1/regimes",
        json={"jurisdiction": "ZA", "name": "SARS VAT", "currency": "USD"},
    )
    rid = r.json()["regimeId"]
    client.post(
        f"/api/v1/regimes/{rid}/rates",
        json={"code": "STD", "kind": "vat", "rate": "0.15"},
    )
    assert client.post(f"/api/v1/regimes/{rid}/activate").json()["state"] == "active"

    r = client.post(
        f"/api/v1/regimes/{rid}/compute",
        json={"code": "STD", "base": _usd("100.00"), "mode": "net"},
    )
    assert r.json()["tax"] == _usd("15.00")
    assert r.json()["gross"] == _usd("115.00")


def test_regime_compute_gross_mode():
    r = client.post(
        "/api/v1/regimes",
        json={"jurisdiction": "GB", "name": "VAT", "currency": "USD"},
    )
    rid = r.json()["regimeId"]
    client.post(
        f"/api/v1/regimes/{rid}/rates",
        json={"code": "STD", "kind": "vat", "rate": "0.20"},
    )
    client.post(f"/api/v1/regimes/{rid}/activate")
    r = client.post(
        f"/api/v1/regimes/{rid}/compute",
        json={"code": "STD", "base": _usd("120.00"), "mode": "gross"},
    )
    assert r.json()["net"] == _usd("100.00")
    assert r.json()["tax"] == _usd("20.00")


def test_regime_activate_empty_conflicts():
    r = client.post(
        "/api/v1/regimes",
        json={"jurisdiction": "ZA", "name": "x", "currency": "USD"},
    )
    rid = r.json()["regimeId"]
    assert client.post(f"/api/v1/regimes/{rid}/activate").status_code == 409


# --------------------------------------------------------------------- assessments


def test_assessment_lifecycle_gated():
    r = client.post(
        "/api/v1/assessments", json={"reference": "inv-1", "currency": "USD"}
    )
    aid = r.json()["assessmentId"]
    client.post(
        f"/api/v1/assessments/{aid}/lines",
        json={"code": "STD", "base": _usd("100.00"), "tax": _usd("15.00")},
    )
    client.post(
        f"/api/v1/assessments/{aid}/lines",
        json={"code": "RED", "base": _usd("50.00"), "tax": _usd("2.50")},
    )
    r = client.post(f"/api/v1/assessments/{aid}/assess")
    assert r.json()["state"] == "assessed"
    assert r.json()["totalTax"] == _usd("17.50")

    r = client.post(f"/api/v1/assessments/{aid}/propose-filing")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-TAX-FILE-001"
    )
    r = client.post(
        f"/api/v1/assessments/{aid}/filed", json={"filing_reference": "VAT-2026-07"}
    )
    assert r.json()["state"] == "filed"


def test_assessment_filing_before_assess_conflicts():
    r = client.post("/api/v1/assessments", json={"reference": "t", "currency": "USD"})
    aid = r.json()["assessmentId"]
    client.post(
        f"/api/v1/assessments/{aid}/lines",
        json={"code": "STD", "base": _usd("100.00"), "tax": _usd("15.00")},
    )
    assert client.post(f"/api/v1/assessments/{aid}/propose-filing").status_code == 409


# --------------------------------------------------------------------- certificates


def test_certificate_lifecycle_gated():
    r = client.post(
        "/api/v1/certificates",
        json={"payee": "Vendor A", "gross": _usd("1000.00"), "rate": "0.15"},
    )
    assert r.status_code == 200
    cid = r.json()["certificateId"]
    assert r.json()["withheld"] == _usd("150.00")
    assert r.json()["payable"] == _usd("850.00")

    assert (
        client.post(
            f"/api/v1/certificates/{cid}/issue", json={"certificate_number": "WHT-001"}
        ).json()["state"]
        == "issued"
    )
    r = client.post(f"/api/v1/certificates/{cid}/propose-remittance")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-TAX-REMIT-001"
    decision_id = r.json()["decisionId"]
    # remitted requires a server-recorded outcome decision (fail-closed)
    assert (
        client.post(
            f"/api/v1/certificates/{cid}/remitted",
            json={"remittance_reference": "REM-1"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/certificates/{cid}/remitted",
            json={
                "remittance_reference": "REM-1",
                "decision": {"decision_id": "caller-minted"},
            },
        ).status_code
        == 409
    )
    r = client.post(
        f"/api/v1/certificates/{cid}/remitted",
        json={
            "remittance_reference": "REM-1",
            "decision": {"decision_id": decision_id},
        },
    )
    assert r.json()["state"] == "remitted"


def test_certificate_not_found():
    assert client.get("/api/v1/certificates/nope").status_code == 404


# --------------------------------------------------------------------- compound compute


def test_compound_compute():
    r = client.post(
        "/api/v1/compute/compound",
        json={"base": _usd("100.00"), "rates": ["0.10", "0.05"]},
    )
    body = r.json()
    assert body["totalTax"] == _usd("15.50")
    assert body["total"] == _usd("115.50")


def test_correlation_header_and_audit():
    r = client.post(
        "/api/v1/assessments",
        json={"reference": "inv-1", "currency": "USD"},
        headers={"X-Correlation-Id": "cid-tax"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-tax"
    aid = r.json()["assessmentId"]
    events = client.get(f"/api/v1/assessments/{aid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.tax.assessment_created.v1"
    assert events[0]["correlationId"] == "cid-tax"
