"""HTTP surface tests for KoreLimit (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


def _new_limit(hard: bool = True) -> str:
    r = client.post(
        "/api/v1/limits",
        json={
            "counterparty": "ACME",
            "currency": "USD",
            "limit": _usd("1000.00"),
            "soft_pct": "80",
            "hard_enforced": hard,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["limitId"]


_move_seq = [0]


def _move(path: str, payload: dict):
    """POST a draw/repay with the now-required idempotency key + reference."""
    _move_seq[0] += 1
    body = dict(payload)
    body.setdefault("reference", f"REF-{_move_seq[0]}")
    return client.post(
        path,
        json=body,
        headers={"X-Idempotency-Key": f"idem-{_move_seq[0]}"},
    )


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korelimit"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-LIMIT-OVERRIDE-001" in body["runbooks"]
    assert "RB-LIMIT-REMEDIATE-001" in body["runbooks"]


# --------------------------------------------------------------------- limits


def test_limit_create_draw_repay_classify():
    lid = _new_limit()
    r = _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("300.00")})
    assert r.json()["used"] == _usd("300.00")
    assert r.json()["status"] == "OK"
    r = client.get(f"/api/v1/limits/{lid}/classify")
    assert r.json()["utilizationPct"] == "30.0000"
    r = _move(f"/api/v1/limits/{lid}/repay", {"amount": _usd("100.00")})
    assert r.json()["used"] == _usd("200.00")


def test_draw_hard_breach_declined():
    lid = _new_limit(hard=True)
    r = _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("1100.00")})
    assert r.status_code == 409
    assert client.get(f"/api/v1/limits/{lid}").json()["used"] == _usd("0.00")


def test_draw_soft_breach_warns():
    lid = _new_limit()
    r = _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("850.00")})
    assert r.json()["status"] == "SOFT_BREACH"


def test_close_requires_zero_used():
    lid = _new_limit()
    _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("100.00")})
    assert client.post(f"/api/v1/limits/{lid}/close", json={}).status_code == 409
    _move(f"/api/v1/limits/{lid}/repay", {"amount": _usd("100.00")})
    assert (
        client.post(f"/api/v1/limits/{lid}/close", json={}).json()["state"] == "closed"
    )


def test_suspend_blocks_draw():
    lid = _new_limit()
    client.post(f"/api/v1/limits/{lid}/suspend", json={"reason": "review"})
    assert (
        _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("1.00")}).status_code
        == 409
    )
    client.post(f"/api/v1/limits/{lid}/reactivate")
    assert _move(f"/api/v1/limits/{lid}/draw", {"amount": _usd("1.00")}).json()["used"] == _usd("1.00")


def test_limit_not_found():
    assert client.get("/api/v1/limits/nope").status_code == 404


# --------------------------------------------------------------------- overrides


def test_override_lifecycle_gated():
    r = client.post(
        "/api/v1/overrides",
        json={"limit_id": "lim-1", "amount": _usd("200.00"), "reason": "facility"},
    )
    assert r.status_code == 200
    oid = r.json()["overrideId"]
    r = client.post(f"/api/v1/overrides/{oid}/propose-approval")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-LIMIT-OVERRIDE-001"
    )
    assert (
        client.post(
            f"/api/v1/overrides/{oid}/approve", json={"approver": "cro"}
        ).json()["state"]
        == "approved"
    )


def test_override_approve_before_proposal_conflicts():
    r = client.post(
        "/api/v1/overrides",
        json={"limit_id": "lim-1", "amount": _usd("200.00"), "reason": "x"},
    )
    oid = r.json()["overrideId"]
    assert (
        client.post(
            f"/api/v1/overrides/{oid}/approve", json={"approver": "cro"}
        ).status_code
        == 409
    )


# --------------------------------------------------------------------- breaches


def test_breach_lifecycle_gated():
    r = client.post(
        "/api/v1/breaches",
        json={
            "limit_id": "lim-1",
            "breach_type": "HARD_BREACH",
            "exposure": _usd("1100.00"),
        },
    )
    assert r.status_code == 200
    bid = r.json()["breachId"]
    assert (
        client.post(
            f"/api/v1/breaches/{bid}/acknowledge", json={"acknowledged_by": "ops"}
        ).json()["state"]
        == "acknowledged"
    )
    r = client.post(f"/api/v1/breaches/{bid}/propose-remediation")
    assert r.json()["gatedExecution"]["runbookId"] == "RB-LIMIT-REMEDIATE-001"
    assert (
        client.post(
            f"/api/v1/breaches/{bid}/resolve", json={"resolution_reference": "REM-1"}
        ).json()["state"]
        == "resolved"
    )


def test_breach_bad_type_rejected():
    r = client.post(
        "/api/v1/breaches",
        json={"limit_id": "lim-1", "breach_type": "MELTDOWN", "exposure": _usd("1.00")},
    )
    assert r.status_code == 400


def test_limit_audit_and_correlation_header():
    r = client.post(
        "/api/v1/limits",
        json={"counterparty": "ACME", "currency": "USD", "limit": _usd("1000.00")},
        headers={"X-Correlation-Id": "cid-lim"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-lim"
    lid = r.json()["limitId"]
    events = client.get(f"/api/v1/limits/{lid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.limit.limit_created.v1"
    assert events[0]["correlationId"] == "cid-lim"
