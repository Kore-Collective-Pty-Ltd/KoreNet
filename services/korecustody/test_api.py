"""KoreCustody — HTTP API tests (FastAPI TestClient, no stubs)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
ISIN = "US0378331005"
ISIN2 = "GB0002634946"
TRADE = "2026-07-15"


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"
    assert "RB-CUSTODY-SETTLE-001" in r["runbooks"]


def test_asset_lifecycle_and_dup():
    r = client.post(
        "/api/v1/assets",
        json={
            "isin": ISIN,
            "name": "Apple Inc",
            "asset_class": "equity",
            "currency": "USD",
        },
    )
    assert r.status_code == 200
    assert r.json()["assetId"] == ISIN
    # duplicate registration is a conflict
    assert (
        client.post(
            "/api/v1/assets",
            json={
                "isin": ISIN,
                "name": "Apple",
                "asset_class": "equity",
                "currency": "USD",
            },
        ).status_code
        == 409
    )
    assert client.post(f"/api/v1/assets/{ISIN}/verify").json()["state"] == "verified"


def test_asset_bad_isin_400():
    assert (
        client.post(
            "/api/v1/assets",
            json={
                "isin": "US0378331004",
                "name": "x",
                "asset_class": "equity",
                "currency": "USD",
            },
        ).status_code
        == 400
    )


def test_account_credit_and_propose_debit():
    aid = client.post(
        "/api/v1/accounts",
        json={"owner": "Fund A", "custodian_bic": "DEUTDEFF", "base_currency": "USD"},
    ).json()["accountId"]
    client.post(f"/api/v1/accounts/{aid}/activate")
    client.post(
        f"/api/v1/accounts/{aid}/credit", json={"isin": ISIN, "quantity": "1000"}
    )
    acct = client.get(f"/api/v1/accounts/{aid}").json()
    assert acct["holdings"][ISIN] == "1000"

    debit = client.post(
        f"/api/v1/accounts/{aid}/propose-debit", json={"isin": ISIN, "quantity": "400"}
    )
    assert debit.status_code == 200
    assert (
        debit.json()["gatedExecution"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-CUSTODY-DEBIT-001"
    )
    # holding unchanged by a proposal
    assert client.get(f"/api/v1/accounts/{aid}").json()["holdings"][ISIN] == "1000"


def test_propose_debit_insufficient_409():
    aid = client.post(
        "/api/v1/accounts",
        json={"owner": "F", "custodian_bic": "DEUTDEFF", "base_currency": "USD"},
    ).json()["accountId"]
    client.post(f"/api/v1/accounts/{aid}/activate")
    client.post(f"/api/v1/accounts/{aid}/credit", json={"isin": ISIN, "quantity": "10"})
    assert (
        client.post(
            f"/api/v1/accounts/{aid}/propose-debit",
            json={"isin": ISIN, "quantity": "11"},
        ).status_code
        == 409
    )


def test_dvp_instruction_lifecycle():
    aid = client.post(
        "/api/v1/accounts",
        json={"owner": "F", "custodian_bic": "DEUTDEFF", "base_currency": "USD"},
    ).json()["accountId"]
    inst = client.post(
        "/api/v1/instructions",
        json={
            "account_id": aid,
            "isin": ISIN,
            "quantity": "1000",
            "direction": "deliver",
            "settlement_type": "dvp",
            "trade_date": TRADE,
            "cash_amount": {"amount": "187500.00", "currency": "USD"},
            "counterparty": "ACME",
        },
    ).json()
    assert inst["settlementDate"] == "2026-07-17"
    iid = inst["instructionId"]
    assert (
        client.post(
            f"/api/v1/instructions/{iid}/match", json={"external_reference": "X"}
        ).json()["state"]
        == "matched"
    )
    settled = client.post(f"/api/v1/instructions/{iid}/propose-settlement").json()
    assert settled["state"] == "settlement_proposed"
    assert settled["cashAmount"] == {"amount": "187500.00", "currency": "USD"}
    assert settled["gatedExecution"]["runbookId"] == "RB-CUSTODY-SETTLE-001"
    assert len(client.get(f"/api/v1/instructions/{iid}/audit").json()["events"]) == 3


def test_dvp_requires_cash_400():
    assert (
        client.post(
            "/api/v1/instructions",
            json={
                "account_id": "a",
                "isin": ISIN,
                "quantity": "1",
                "direction": "deliver",
                "settlement_type": "dvp",
                "trade_date": TRADE,
            },
        ).status_code
        == 400
    )


def test_settlement_requires_matched_409():
    iid = client.post(
        "/api/v1/instructions",
        json={
            "account_id": "a",
            "isin": ISIN2,
            "quantity": "1",
            "direction": "receive",
            "settlement_type": "fop",
            "trade_date": TRADE,
        },
    ).json()["instructionId"]
    assert (
        client.post(f"/api/v1/instructions/{iid}/propose-settlement").status_code == 409
    )


def test_not_found():
    assert client.get("/api/v1/accounts/nope").status_code == 404
    assert client.get("/api/v1/instructions/nope").status_code == 404
    assert client.get("/api/v1/assets/nope").status_code == 404
