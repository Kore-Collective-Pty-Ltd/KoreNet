"""HTTP surface tests for KoreTreasury (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _recorded_decision(**overrides):
    """Record a durable outcome decision server-side; return its reference.

    mark_settled rejects caller-minted decisions — the caller must present
    ``{"decision_id": ...}`` of a decision recorded via
    POST /api/v1/outcome-decisions.
    """
    body = {
        "decision": "accept_for_purpose",
        "scope": "treasury.sweep_settlement",
        "rule_id": "runbook-evidenced",
        "decider": "runbook-executor",
        "next_authorised_action": "reconcile",
        "evidence_ref": "SET-REF-EVIDENCE-1",
    }
    body.update(overrides)
    r = client.post("/api/v1/outcome-decisions", json=body)
    assert r.status_code == 200, r.text
    return {"decision_id": r.json()["decision_id"]}


def _m(amount: str, currency: str = "USD") -> dict:
    return {"amount": amount, "currency": currency}


# --------------------------------------------------------------------- health


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["service"] == "koretreasury"


def test_readyz_propose_only():
    r = client.get("/readyz")
    body = r.json()
    assert body["executionMode"] == "propose-only"
    assert "RB-TREASURY-SWEEP-001" in body["runbooks"]


def test_readyz_returns_503_when_persistence_is_unavailable(monkeypatch):
    import app as treasury_app

    monkeypatch.setattr(treasury_app._store, "persistence_health", lambda _cid: {
        "ready": False, "provider": "sqlserver", "reason": "SQL persistence unavailable"
    })
    response = client.get("/readyz", headers={"X-Correlation-Id": "readiness-test"})
    assert response.status_code == 503
    assert response.json()["status"] == "not-ready"
    assert response.json()["correlationId"] == "readiness-test"


def test_read_only_mirror_and_compatibility_routes():
    headers = {"X-Correlation-Id": "mirror-route-test"}
    mirror = client.get("/api/v1/treasury-mirror/snapshot", headers=headers)
    compatibility = client.get("/api/v1/korenet/treasury/snapshot", headers=headers)

    assert mirror.status_code == 200
    assert compatibility.status_code == 200
    assert mirror.json()["executionMode"] == "read-only"
    assert mirror.json()["correlationId"] == "mirror-route-test"
    assert compatibility.json()["source"] == "koretreasury-event-store"


# --------------------------------------------------------------------- accounts


def test_open_credit_debit_account():
    r = client.post("/api/v1/accounts", json={"name": "Ops", "currency": "USD"})
    assert r.status_code == 200
    acct = r.json()
    assert acct["balance"] == _m("0.00")
    aid = acct["accountId"]

    r = client.post(f"/api/v1/accounts/{aid}/credit", json={"amount": _m("100.00")})
    assert r.json()["balance"] == _m("100.00")

    r = client.post(f"/api/v1/accounts/{aid}/debit", json={"amount": _m("30.00")})
    assert r.json()["balance"] == _m("70.00")


def test_debit_overdraw_conflicts():
    r = client.post("/api/v1/accounts", json={"name": "Ops", "currency": "USD"})
    aid = r.json()["accountId"]
    client.post(f"/api/v1/accounts/{aid}/credit", json={"amount": _m("10.00")})
    r = client.post(f"/api/v1/accounts/{aid}/debit", json={"amount": _m("50.00")})
    assert r.status_code == 409


def test_freeze_blocks_then_unfreeze():
    r = client.post("/api/v1/accounts", json={"name": "Ops", "currency": "USD"})
    aid = r.json()["accountId"]
    assert (
        client.post(f"/api/v1/accounts/{aid}/freeze", json={"reason": "x"}).json()[
            "state"
        ]
        == "frozen"
    )
    assert (
        client.post(
            f"/api/v1/accounts/{aid}/credit", json={"amount": _m("1.00")}
        ).status_code
        == 409
    )
    assert client.post(f"/api/v1/accounts/{aid}/unfreeze").json()["state"] == "open"


def test_close_requires_zero_balance():
    r = client.post(
        "/api/v1/accounts",
        json={"name": "Ops", "currency": "USD", "opening_balance": _m("5.00")},
    )
    aid = r.json()["accountId"]
    assert client.post(f"/api/v1/accounts/{aid}/close", json={}).status_code == 409
    client.post(f"/api/v1/accounts/{aid}/debit", json={"amount": _m("5.00")})
    assert (
        client.post(f"/api/v1/accounts/{aid}/close", json={}).json()["state"]
        == "closed"
    )


def test_account_audit_trail():
    r = client.post("/api/v1/accounts", json={"name": "Ops", "currency": "USD"})
    aid = r.json()["accountId"]
    client.post(f"/api/v1/accounts/{aid}/credit", json={"amount": _m("1.00")})
    events = client.get(f"/api/v1/accounts/{aid}/audit").json()["events"]
    assert [e["eventType"] for e in events] == [
        "korenet.treasury.account_opened.v1",
        "korenet.treasury.account_credited.v1",
    ]


def test_account_not_found():
    assert client.get("/api/v1/accounts/nope").status_code == 404


def test_invalid_money_rejected():
    r = client.post(
        "/api/v1/accounts",
        json={"name": "Ops", "currency": "USD", "opening_balance": _m("1.999")},
    )
    assert r.status_code == 400


# --------------------------------------------------------------------- profiles


def test_configure_and_assess_profile():
    r = client.post(
        "/api/v1/profiles",
        json={
            "currency": "USD",
            "target_buffer": _m("200.00"),
            "minimum": _m("100.00"),
        },
    )
    assert r.status_code == 200
    pid = r.json()["profileId"]
    r = client.post(f"/api/v1/profiles/{pid}/assess", json={"available": _m("350.00")})
    body = r.json()
    assert body["status"] == "SURPLUS"
    assert body["sweepable"] == _m("150.00")


def test_configure_minimum_exceeds_target_rejected():
    r = client.post(
        "/api/v1/profiles",
        json={
            "currency": "USD",
            "target_buffer": _m("100.00"),
            "minimum": _m("200.00"),
        },
    )
    assert r.status_code == 400


def test_propose_rebalance_is_gated():
    r = client.post(
        "/api/v1/profiles",
        json={
            "currency": "USD",
            "target_buffer": _m("200.00"),
            "minimum": _m("100.00"),
        },
    )
    pid = r.json()["profileId"]
    r = client.post(
        f"/api/v1/profiles/{pid}/propose-rebalance", json={"available": _m("50.00")}
    )
    body = r.json()
    assert body["state"] == "rebalance_proposed"
    gate = body["gatedExecution"]
    assert gate["runbookId"] == "RB-TREASURY-REBALANCE-001"
    assert (
        gate["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-TREASURY-REBALANCE-001"
    )


def test_update_buffers():
    r = client.post(
        "/api/v1/profiles",
        json={
            "currency": "USD",
            "target_buffer": _m("200.00"),
            "minimum": _m("100.00"),
        },
    )
    pid = r.json()["profileId"]
    r = client.post(
        f"/api/v1/profiles/{pid}/buffers",
        json={"target_buffer": _m("500.00"), "minimum": _m("250.00")},
    )
    assert r.json()["targetBuffer"] == _m("500.00")


# --------------------------------------------------------------------- sweeps


def test_sweep_lifecycle_gated_settlement():
    r = client.post(
        "/api/v1/sweeps",
        json={
            "from_account": "acct-a",
            "to_account": "acct-b",
            "amount": _m("1000.00"),
            "purpose": "top-up",
        },
    )
    assert r.status_code == 200
    sid = r.json()["sweepId"]
    assert r.json()["state"] == "draft"

    assert (
        client.post(f"/api/v1/sweeps/{sid}/approve", json={"approver": "ops"}).json()[
            "state"
        ]
        == "approved"
    )

    r = client.post(f"/api/v1/sweeps/{sid}/propose-settlement")
    body = r.json()
    assert body["state"] == "settlement_proposed"
    assert body["gatedExecution"]["runbookId"] == "RB-TREASURY-SWEEP-001"

    r = client.post(
        f"/api/v1/sweeps/{sid}/settled",
        json={"settlement_reference": "SET-1", "decision": _recorded_decision()},
    )
    assert r.json()["state"] == "settled"


def test_sweep_same_account_rejected():
    r = client.post(
        "/api/v1/sweeps",
        json={"from_account": "a", "to_account": "a", "amount": _m("1.00")},
    )
    assert r.status_code == 400


def test_sweep_propose_requires_approval():
    r = client.post(
        "/api/v1/sweeps",
        json={"from_account": "a", "to_account": "b", "amount": _m("1.00")},
    )
    sid = r.json()["sweepId"]
    assert client.post(f"/api/v1/sweeps/{sid}/propose-settlement").status_code == 409


def test_sweep_cancel():
    r = client.post(
        "/api/v1/sweeps",
        json={"from_account": "a", "to_account": "b", "amount": _m("1.00")},
    )
    sid = r.json()["sweepId"]
    assert (
        client.post(f"/api/v1/sweeps/{sid}/cancel", json={"reason": "dup"}).json()[
            "state"
        ]
        == "cancelled"
    )


def test_sweep_audit_and_correlation_header():
    r = client.post(
        "/api/v1/sweeps",
        json={"from_account": "a", "to_account": "b", "amount": _m("1.00")},
        headers={"X-Correlation-Id": "cid-abc"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-abc"
    sid = r.json()["sweepId"]
    events = client.get(f"/api/v1/sweeps/{sid}/audit").json()["events"]
    assert events[0]["correlationId"] == "cid-abc"
