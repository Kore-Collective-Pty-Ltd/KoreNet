"""KoreCollateral — HTTP API tests (FastAPI TestClient, no stubs)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def _usd(a):
    return {"amount": a, "currency": "USD"}


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"
    assert "RB-COLLATERAL-SETTLE-001" in r["runbooks"]


def test_agreement_lifecycle():
    a = client.post(
        "/api/v1/agreements",
        json={
            "party_a": "Bank A",
            "party_b": "Fund B",
            "base_currency": "USD",
            "threshold": _usd("100000.00"),
            "mta": _usd("50000.00"),
        },
    )
    assert a.status_code == 200
    aid = a.json()["agreementId"]
    assert (
        client.post(
            f"/api/v1/agreements/{aid}/haircut",
            json={"asset_class": "govt_bond", "haircut": "0.02"},
        ).json()["haircuts"]["govt_bond"]
        == "0.02"
    )
    assert client.post(f"/api/v1/agreements/{aid}/activate").json()["state"] == "active"
    assert len(client.get(f"/api/v1/agreements/{aid}/audit").json()["events"]) == 3


def test_agreement_bad_currency_400():
    assert (
        client.post(
            "/api/v1/agreements",
            json={
                "party_a": "A",
                "party_b": "B",
                "base_currency": "USD",
                "threshold": {"amount": "1.00", "currency": "EUR"},
                "mta": _usd("0.00"),
            },
        ).status_code
        == 400
    )


def test_position_pledge_and_margin_call():
    pos = client.post(
        "/api/v1/positions",
        json={
            "agreement_id": "agr-1",
            "base_currency": "USD",
            "exposure": _usd("1000000.00"),
            "threshold": _usd("100000.00"),
            "mta": _usd("50000.00"),
        },
    ).json()
    pid = pos["positionId"]
    assert pos["margin"]["callRequired"] is True  # nothing posted yet

    client.post(
        f"/api/v1/positions/{pid}/pledge",
        json={
            "asset_class": "govt_bond",
            "market_value": _usd("500000.00"),
            "haircut": "0.00",
        },
    )
    snap = client.get(f"/api/v1/positions/{pid}").json()
    assert snap["postedCollateral"] == _usd("500000.00")

    call = client.post(f"/api/v1/positions/{pid}/propose-margin-call").json()
    assert (
        call["gatedExecution"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-COLLATERAL-MARGINCALL-001"
    )
    # collateral unchanged by the proposal
    assert client.get(f"/api/v1/positions/{pid}").json()["postedCollateral"] == _usd(
        "500000.00"
    )


def test_no_margin_call_when_covered_409():
    pid = client.post(
        "/api/v1/positions",
        json={
            "agreement_id": "agr-2",
            "base_currency": "USD",
            "exposure": _usd("400000.00"),
            "threshold": _usd("100000.00"),
            "mta": _usd("50000.00"),
        },
    ).json()["positionId"]
    client.post(
        f"/api/v1/positions/{pid}/pledge",
        json={
            "asset_class": "cash",
            "market_value": _usd("500000.00"),
            "haircut": "0.00",
        },
    )
    assert (
        client.post(f"/api/v1/positions/{pid}/propose-margin-call").status_code == 409
    )


def test_margin_call_lifecycle():
    call = client.post(
        "/api/v1/margin-calls",
        json={
            "agreement_id": "agr-1",
            "position_id": "pos-1",
            "direction": "deliver",
            "call_amount": _usd("400000.00"),
        },
    ).json()
    cid = call["marginCallId"]
    assert client.post(f"/api/v1/margin-calls/{cid}/agree").json()["state"] == "agreed"
    settled = client.post(f"/api/v1/margin-calls/{cid}/propose-settlement").json()
    assert settled["state"] == "settlement_proposed"
    assert settled["gatedExecution"]["runbookId"] == "RB-COLLATERAL-SETTLE-001"
    assert len(client.get(f"/api/v1/margin-calls/{cid}/audit").json()["events"]) == 3


def test_margin_call_settlement_requires_agreed_409():
    cid = client.post(
        "/api/v1/margin-calls",
        json={
            "agreement_id": "a",
            "position_id": "p",
            "direction": "return",
            "call_amount": _usd("10000.00"),
        },
    ).json()["marginCallId"]
    assert (
        client.post(f"/api/v1/margin-calls/{cid}/propose-settlement").status_code == 409
    )


def test_not_found():
    assert client.get("/api/v1/agreements/nope").status_code == 404
    assert client.get("/api/v1/positions/nope").status_code == 404
    assert client.get("/api/v1/margin-calls/nope").status_code == 404
