"""HTTP surface tests for KoreFees (FastAPI TestClient)."""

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
    assert client.get("/healthz").json()["service"] == "korefees"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-FEES-CHARGE-001" in body["runbooks"]
    assert "RB-FEES-REBATE-001" in body["runbooks"]


# --------------------------------------------------------------------- schedules


def test_schedule_rules_publish_quote():
    r = client.post("/api/v1/schedules", json={"name": "std", "currency": "USD"})
    sid = r.json()["scheduleId"]
    client.post(
        f"/api/v1/schedules/{sid}/rules",
        json={"code": "WIRE", "method": "flat", "params": {"amount": _usd("25.00")}},
    )
    client.post(
        f"/api/v1/schedules/{sid}/rules",
        json={"code": "FX", "method": "percentage", "params": {"rate": "0.015"}},
    )
    client.post(
        f"/api/v1/schedules/{sid}/rules",
        json={
            "code": "TIER",
            "method": "tiered",
            "params": {"tiers": [["1000", "0.02"], [None, "0.01"]]},
        },
    )
    assert (
        client.post(f"/api/v1/schedules/{sid}/publish").json()["state"] == "published"
    )

    r = client.post(
        f"/api/v1/schedules/{sid}/quote", json={"code": "FX", "base": _usd("1000.00")}
    )
    assert r.json()["fee"] == _usd("15.00")
    r = client.post(
        f"/api/v1/schedules/{sid}/quote", json={"code": "TIER", "base": _usd("2000.00")}
    )
    assert r.json()["fee"] == _usd("30.00")


def test_schedule_publish_empty_conflicts():
    r = client.post("/api/v1/schedules", json={"name": "std", "currency": "USD"})
    sid = r.json()["scheduleId"]
    assert client.post(f"/api/v1/schedules/{sid}/publish").status_code == 409


def test_schedule_quote_unknown_rule():
    r = client.post("/api/v1/schedules", json={"name": "std", "currency": "USD"})
    sid = r.json()["scheduleId"]
    client.post(
        f"/api/v1/schedules/{sid}/rules",
        json={"code": "WIRE", "method": "flat", "params": {"amount": _usd("25.00")}},
    )
    r = client.post(
        f"/api/v1/schedules/{sid}/quote", json={"code": "NOPE", "base": _usd("100.00")}
    )
    assert r.status_code == 400


# --------------------------------------------------------------------- assessments


def test_assessment_lifecycle_gated():
    r = client.post(
        "/api/v1/assessments", json={"reference": "txn-1", "currency": "USD"}
    )
    aid = r.json()["assessmentId"]
    client.post(
        f"/api/v1/assessments/{aid}/charges",
        json={"code": "WIRE", "amount": _usd("25.00")},
    )
    client.post(
        f"/api/v1/assessments/{aid}/charges",
        json={"code": "FX", "amount": _usd("15.00")},
    )
    r = client.post(f"/api/v1/assessments/{aid}/assess")
    assert r.json()["state"] == "assessed"
    assert r.json()["total"] == _usd("40.00")

    r = client.post(f"/api/v1/assessments/{aid}/propose-charge")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-FEES-CHARGE-001"
    )
    r = client.post(
        f"/api/v1/assessments/{aid}/charged", json={"charge_reference": "CHG-1"}
    )
    assert r.json()["state"] == "charged"


def test_assessment_charge_before_assess_conflicts():
    r = client.post("/api/v1/assessments", json={"reference": "t", "currency": "USD"})
    aid = r.json()["assessmentId"]
    client.post(
        f"/api/v1/assessments/{aid}/charges",
        json={"code": "WIRE", "amount": _usd("25.00")},
    )
    assert client.post(f"/api/v1/assessments/{aid}/propose-charge").status_code == 409


def test_assessment_audit_and_correlation_header():
    r = client.post(
        "/api/v1/assessments",
        json={"reference": "txn-1", "currency": "USD"},
        headers={"X-Correlation-Id": "cid-fee"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-fee"
    aid = r.json()["assessmentId"]
    events = client.get(f"/api/v1/assessments/{aid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.fees.assessment_created.v1"
    assert events[0]["correlationId"] == "cid-fee"


# --------------------------------------------------------------------- rebates


def test_rebate_lifecycle_gated():
    r = client.post(
        "/api/v1/rebates",
        json={"assessment_id": "a-1", "amount": _usd("40.00"), "reason": "overcharge"},
    )
    assert r.status_code == 200
    rid = r.json()["rebateId"]
    assert (
        client.post(f"/api/v1/rebates/{rid}/approve", json={"approver": "ops"}).json()[
            "state"
        ]
        == "approved"
    )
    r = client.post(f"/api/v1/rebates/{rid}/propose-payout")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-FEES-REBATE-001"
    decision_id = r.json()["decisionId"]
    # settled requires a server-recorded outcome decision (fail-closed):
    # a caller-minted or missing decision_id is refused before any write.
    assert (
        client.post(
            f"/api/v1/rebates/{rid}/settled",
            json={"settlement_reference": "SET-1"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/rebates/{rid}/settled",
            json={
                "settlement_reference": "SET-1",
                "decision": {"decision_id": "caller-minted"},
            },
        ).status_code
        == 409
    )
    r = client.post(
        f"/api/v1/rebates/{rid}/settled",
        json={
            "settlement_reference": "SET-1",
            "decision": {"decision_id": decision_id},
        },
    )
    assert r.json()["state"] == "settled"


def test_rebate_payout_before_approval_conflicts():
    r = client.post(
        "/api/v1/rebates", json={"assessment_id": "a-1", "amount": _usd("40.00")}
    )
    rid = r.json()["rebateId"]
    assert client.post(f"/api/v1/rebates/{rid}/propose-payout").status_code == 409


def test_rebate_not_found():
    assert client.get("/api/v1/rebates/nope").status_code == 404
