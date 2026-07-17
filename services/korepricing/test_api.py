"""HTTP surface tests for KorePricing (FastAPI TestClient)."""

from __future__ import annotations

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from app import app  # noqa: E402

client = TestClient(app)


def _usd(x: str) -> dict:
    return {"amount": x, "currency": "USD"}


def _new_bond() -> str:
    r = client.post(
        "/api/v1/instruments",
        json={
            "symbol": "UST-5Y",
            "asset_class": "bond",
            "currency": "USD",
            "face": _usd("1000.00"),
            "coupon_rate": "0.05",
            "periods": 10,
            "freq": 1,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["instrumentId"]


# --------------------------------------------------------------------- health


def test_healthz():
    assert client.get("/healthz").json()["service"] == "korepricing"


def test_readyz_propose_only():
    body = client.get("/readyz").json()
    assert body["executionMode"] == "propose-only"
    assert "RB-PRICING-REVALUE-001" in body["runbooks"]


# --------------------------------------------------------------------- instruments


def test_list_and_price_bond():
    iid = _new_bond()
    r = client.post(f"/api/v1/instruments/{iid}/price", json={"ytm": "0.05"})
    assert r.json()["cleanPricePer100"] == "100.000000"


def test_bond_without_face_rejected():
    r = client.post(
        "/api/v1/instruments",
        json={"symbol": "X", "asset_class": "bond", "currency": "USD"},
    )
    assert r.status_code == 400


def test_instrument_suspend_relist():
    iid = _new_bond()
    assert (
        client.post(
            f"/api/v1/instruments/{iid}/suspend", json={"reason": "halt"}
        ).json()["state"]
        == "suspended"
    )
    assert client.post(f"/api/v1/instruments/{iid}/relist").json()["state"] == "listed"


def test_instrument_mature_then_price_conflicts():
    iid = _new_bond()
    client.post(f"/api/v1/instruments/{iid}/mature")
    r = client.post(f"/api/v1/instruments/{iid}/price", json={"ytm": "0.05"})
    assert r.status_code == 400


def test_instrument_audit():
    iid = _new_bond()
    events = client.get(f"/api/v1/instruments/{iid}/audit").json()["events"]
    assert events[0]["eventType"] == "korenet.pricing.instrument_listed.v1"


def test_instrument_not_found():
    assert client.get("/api/v1/instruments/nope").status_code == 404


# --------------------------------------------------------------------- books


def test_book_publish_mark():
    r = client.post("/api/v1/books", json={"name": "EOD", "currency": "USD"})
    bid = r.json()["bookId"]
    r = client.post(
        f"/api/v1/books/{bid}/marks",
        json={
            "instrument_id": "i1",
            "unit_price": _usd("101.25"),
            "as_of": "2026-07-17",
        },
    )
    body = r.json()
    assert body["markCount"] == 1
    assert body["marks"]["i1"]["unitPrice"] == _usd("101.25")


def test_book_mark_currency_mismatch_conflicts():
    r = client.post("/api/v1/books", json={"name": "EOD", "currency": "USD"})
    bid = r.json()["bookId"]
    r = client.post(
        f"/api/v1/books/{bid}/marks",
        json={
            "instrument_id": "i1",
            "unit_price": {"amount": "1.00", "currency": "EUR"},
            "as_of": "d",
        },
    )
    assert r.status_code == 409


# --------------------------------------------------------------------- runs


def test_run_value_and_propose_revaluation_gated():
    r = client.post("/api/v1/runs", json={"name": "book-A", "currency": "USD"})
    rid = r.json()["runId"]
    client.post(
        f"/api/v1/runs/{rid}/positions",
        json={"instrument_id": "i1", "quantity": "10", "unit_cost": _usd("100.00")},
    )
    client.post(
        f"/api/v1/runs/{rid}/positions",
        json={"instrument_id": "i2", "quantity": "5", "unit_cost": _usd("200.00")},
    )
    r = client.post(
        f"/api/v1/runs/{rid}/value",
        json={"marks": {"i1": _usd("101.00"), "i2": _usd("199.00")}},
    )
    body = r.json()
    assert body["state"] == "valued"
    assert body["netPnl"] == _usd("5.00")

    r = client.post(f"/api/v1/runs/{rid}/propose-revaluation")
    body = r.json()
    assert body["state"] == "revaluation_proposed"
    assert body["gatedExecution"]["confirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-PRICING-REVALUE-001"
    )

    assert client.post(f"/api/v1/runs/{rid}/close").json()["state"] == "closed"


def test_run_missing_mark_conflicts():
    r = client.post("/api/v1/runs", json={"name": "b", "currency": "USD"})
    rid = r.json()["runId"]
    client.post(
        f"/api/v1/runs/{rid}/positions",
        json={"instrument_id": "i1", "quantity": "10", "unit_cost": _usd("100.00")},
    )
    r = client.post(f"/api/v1/runs/{rid}/value", json={"marks": {}})
    assert r.status_code == 409


def test_run_propose_before_value_conflicts():
    r = client.post("/api/v1/runs", json={"name": "b", "currency": "USD"})
    rid = r.json()["runId"]
    assert client.post(f"/api/v1/runs/{rid}/propose-revaluation").status_code == 409


def test_run_correlation_header_and_audit():
    r = client.post(
        "/api/v1/runs",
        json={"name": "book-A", "currency": "USD"},
        headers={"X-Correlation-Id": "cid-run"},
    )
    assert r.headers["X-Correlation-Id"] == "cid-run"
    rid = r.json()["runId"]
    events = client.get(f"/api/v1/runs/{rid}/audit").json()["events"]
    assert events[0]["correlationId"] == "cid-run"
