"""KoreFX Treasury — HTTP API tests (FastAPI TestClient, no stubs)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
TRADE = "2026-07-15"


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"
    assert "RB-FX-DEAL-SETTLE-001" in r["runbooks"]


def test_deal_full_lifecycle():
    q = client.post(
        "/api/v1/deals",
        json={
            "pair": "EURUSD",
            "side": "buy",
            "notional": {"amount": "1000000.00", "currency": "EUR"},
            "rate": "1.0875",
            "trade_date": TRADE,
            "tenor": "SPOT",
            "counterparty": "ACME-BANK",
        },
    )
    assert q.status_code == 200
    deal = q.json()
    assert deal["counterAmount"] == {"amount": "1087500.00", "currency": "USD"}
    assert deal["valueDate"] == "2026-07-17"
    did = deal["dealId"]

    assert client.post(f"/api/v1/deals/{did}/book").json()["state"] == "booked"
    assert (
        client.post(
            f"/api/v1/deals/{did}/confirm", json={"external_reference": "REF1"}
        ).json()["state"]
        == "confirmed"
    )
    settled = client.post(f"/api/v1/deals/{did}/propose-settlement").json()
    assert settled["state"] == "settlement_proposed"
    assert (
        settled["gatedExecution"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-FX-DEAL-SETTLE-001"
    )

    audit = client.get(f"/api/v1/deals/{did}/audit").json()
    assert len(audit["events"]) == 4


def test_deal_bad_notional_currency():
    r = client.post(
        "/api/v1/deals",
        json={
            "pair": "EURUSD",
            "side": "buy",
            "notional": {"amount": "1000.00", "currency": "USD"},
            "rate": "1.0875",
            "trade_date": TRADE,
        },
    )
    assert r.status_code == 400


def test_deal_not_found():
    assert client.get("/api/v1/deals/nope").status_code == 404
    assert client.post("/api/v1/deals/nope/book").status_code == 404


def test_settlement_requires_confirmed():
    did = client.post(
        "/api/v1/deals",
        json={
            "pair": "GBPUSD",
            "side": "sell",
            "notional": {"amount": "500000.00", "currency": "GBP"},
            "rate": "1.50",
            "trade_date": TRADE,
        },
    ).json()["dealId"]
    # not booked/confirmed yet
    assert client.post(f"/api/v1/deals/{did}/propose-settlement").status_code == 409


def test_book_apply_deal_and_limit_guard():
    # open book, set a tight EUR limit, book+confirm a deal, then applying breaches
    bid = client.post(
        "/api/v1/books", json={"name": "G10", "base_currency": "USD"}
    ).json()["bookId"]
    client.post(
        f"/api/v1/books/{bid}/limit", json={"currency": "EUR", "limit": "500000"}
    )

    did = client.post(
        "/api/v1/deals",
        json={
            "pair": "EURUSD",
            "side": "buy",
            "notional": {"amount": "1000000.00", "currency": "EUR"},
            "rate": "1.0875",
            "trade_date": TRADE,
        },
    ).json()["dealId"]
    client.post(f"/api/v1/deals/{did}/book")
    client.post(f"/api/v1/deals/{did}/confirm", json={})

    breach = client.post(f"/api/v1/books/{bid}/apply-deal", json={"deal_id": did})
    assert breach.status_code == 409  # over EUR limit, fail-closed

    # raise the limit, now it applies
    client.post(
        f"/api/v1/books/{bid}/limit", json={"currency": "EUR", "limit": "2000000"}
    )
    client.post(
        f"/api/v1/books/{bid}/limit", json={"currency": "USD", "limit": "5000000"}
    )
    ok = client.post(f"/api/v1/books/{bid}/apply-deal", json={"deal_id": did})
    assert ok.status_code == 200
    assert ok.json()["positions"]["EUR"] == "1000000.00"

    rebal = client.post(f"/api/v1/books/{bid}/propose-rebalance").json()
    assert rebal["gatedExecution"]["runbookId"] == "RB-FX-BOOK-REBALANCE-001"


def test_book_suspend_reactivate():
    bid = client.post(
        "/api/v1/books", json={"name": "EM", "base_currency": "USD"}
    ).json()["bookId"]
    assert (
        client.post(f"/api/v1/books/{bid}/suspend", json={"reason": "eod"}).json()[
            "state"
        ]
        == "suspended"
    )
    # apply blocked while suspended
    did = client.post(
        "/api/v1/deals",
        json={
            "pair": "USDZAR",
            "side": "buy",
            "notional": {"amount": "1000000.00", "currency": "USD"},
            "rate": "18.25",
            "trade_date": TRADE,
        },
    ).json()["dealId"]
    client.post(f"/api/v1/deals/{did}/book")
    client.post(f"/api/v1/deals/{did}/confirm", json={})
    assert (
        client.post(
            f"/api/v1/books/{bid}/apply-deal", json={"deal_id": did}
        ).status_code
        == 409
    )
    assert client.post(f"/api/v1/books/{bid}/reactivate").json()["state"] == "active"


def test_ratecard_publish_and_cross_rate_lookup():
    cid = client.post(
        "/api/v1/rate-cards", json={"name": "London", "base_currency": "USD"}
    ).json()["cardId"]
    client.post(
        f"/api/v1/rate-cards/{cid}/quotes", json={"pair": "EURUSD", "rate": "1.20"}
    )
    client.post(
        f"/api/v1/rate-cards/{cid}/quotes", json={"pair": "GBPUSD", "rate": "1.50"}
    )
    assert (
        client.post(f"/api/v1/rate-cards/{cid}/publish").json()["state"] == "published"
    )

    direct = client.get(f"/api/v1/rate-cards/{cid}/rate/EURUSD").json()
    assert direct["rate"] == "1.20" and direct["derived"] is False

    cross = client.get(f"/api/v1/rate-cards/{cid}/rate/EURGBP").json()
    assert cross["rate"] == "0.8" and cross["derived"] is True


def test_ratecard_publish_without_quotes_409():
    cid = client.post(
        "/api/v1/rate-cards", json={"name": "Empty", "base_currency": "USD"}
    ).json()["cardId"]
    assert client.post(f"/api/v1/rate-cards/{cid}/publish").status_code == 409
