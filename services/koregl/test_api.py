"""HTTP surface tests for KoreGL (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


def _open_account(code: str, name: str, atype: str) -> str:
    r = client.post(
        "/api/v1/accounts",
        json={"code": code, "name": name, "account_type": atype, "currency": "USD"},
    )
    assert r.status_code == 200, r.text
    return r.json()["accountId"]


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "koregl"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-GL-PERIOD-CLOSE-001" in body["runbooks"]


# --------------------------------------------------------------------- accounts + journal posting


def test_post_journal_updates_account_balances():
    cash = _open_account("1000", "Cash", "asset")
    rev = _open_account("4000", "Revenue", "revenue")
    p = client.post(
        "/api/v1/periods", json={"name": "2026-07", "currency": "USD"}
    ).json()
    pid = p["periodId"]

    r = client.post(
        "/api/v1/journals",
        json={
            "period_id": pid,
            "currency": "USD",
            "description": "sale",
            "lines": [
                {"account_id": cash, "side": "debit", "amount": _usd("100.00")},
                {"account_id": rev, "side": "credit", "amount": _usd("100.00")},
            ],
        },
    )
    assert r.status_code == 200
    jid = r.json()["journalId"]
    assert r.json()["debitTotal"] == _usd("100.00")

    r = client.post(f"/api/v1/journals/{jid}/post")
    assert r.json()["state"] == "posted"

    assert client.get(f"/api/v1/accounts/{cash}").json()["balance"] == _usd("100.00")
    assert client.get(f"/api/v1/accounts/{rev}").json()["balance"] == _usd("100.00")


def test_unbalanced_journal_rejected():
    a1 = _open_account("1001", "A", "asset")
    a2 = _open_account("2001", "B", "liability")
    r = client.post(
        "/api/v1/journals",
        json={
            "period_id": "p1",
            "currency": "USD",
            "lines": [
                {"account_id": a1, "side": "debit", "amount": _usd("100.00")},
                {"account_id": a2, "side": "credit", "amount": _usd("90.00")},
            ],
        },
    )
    assert r.status_code == 400


def test_post_journal_missing_account_conflicts():
    a1 = _open_account("1002", "A", "asset")
    r = client.post(
        "/api/v1/journals",
        json={
            "period_id": "p1",
            "currency": "USD",
            "lines": [
                {"account_id": a1, "side": "debit", "amount": _usd("50.00")},
                {"account_id": "ghost", "side": "credit", "amount": _usd("50.00")},
            ],
        },
    )
    jid = r.json()["journalId"]
    assert client.post(f"/api/v1/journals/{jid}/post").status_code == 409


def test_account_archive_nonzero_conflicts():
    cash = _open_account("1003", "Cash", "asset")
    rev = _open_account("4003", "Revenue", "revenue")
    p = client.post("/api/v1/periods", json={"name": "p", "currency": "USD"}).json()
    r = client.post(
        "/api/v1/journals",
        json={
            "period_id": p["periodId"],
            "currency": "USD",
            "lines": [
                {"account_id": cash, "side": "debit", "amount": _usd("10.00")},
                {"account_id": rev, "side": "credit", "amount": _usd("10.00")},
            ],
        },
    )
    client.post(f"/api/v1/journals/{r.json()['journalId']}/post")
    assert client.post(f"/api/v1/accounts/{cash}/archive", json={}).status_code == 409


# --------------------------------------------------------------------- periods


def test_period_close_gated():
    p = client.post(
        "/api/v1/periods", json={"name": "2026-08", "currency": "USD"}
    ).json()
    pid = p["periodId"]
    r = client.post(f"/api/v1/periods/{pid}/propose-close")
    assert r.json()["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-GL-PERIOD-CLOSE-001"
    )
    r = client.post(
        f"/api/v1/periods/{pid}/closed", json={"close_reference": "CLOSE-1"}
    )
    assert r.json()["state"] == "closed"


# --------------------------------------------------------------------- trial balance


def test_trial_balance_balances():
    cash = _open_account("1500", "Cash TB", "asset")
    rev = _open_account("4500", "Revenue TB", "revenue")
    p = client.post("/api/v1/periods", json={"name": "tb", "currency": "USD"}).json()
    r = client.post(
        "/api/v1/journals",
        json={
            "period_id": p["periodId"],
            "currency": "USD",
            "lines": [
                {"account_id": cash, "side": "debit", "amount": _usd("500.00")},
                {"account_id": rev, "side": "credit", "amount": _usd("500.00")},
            ],
        },
    )
    client.post(f"/api/v1/journals/{r.json()['journalId']}/post")
    tb = client.get("/api/v1/trial-balance", params={"currency": "USD"}).json()
    assert tb["balanced"] is True
    # debit total must equal credit total across the whole ledger
    assert tb["debitTotal"] == tb["creditTotal"]


def test_account_audit_and_correlation_header():
    r = client.post(
        "/api/v1/accounts",
        json={"code": "1600", "name": "X", "account_type": "asset", "currency": "USD"},
        headers={"X-Correlation-Id": "cid-gl"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-gl"
    aid = r.json()["accountId"]
    events = client.get(f"/api/v1/accounts/{aid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.gl.account_opened.v1"
    assert events[0]["correlationId"] == "cid-gl"


def test_account_not_found():
    assert client.get("/api/v1/accounts/nope").status_code == 404
