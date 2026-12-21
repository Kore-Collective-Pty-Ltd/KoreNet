"""Smoke tests for the quantum-v13-router service surface."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep the service in report-only auth mode for tests (no key material).
os.environ["QUANTUMV13_AUTH_ENFORCE"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

client = TestClient(app)


def test_health_contract():
    for path in ("/health", "/health/ready", "/health/live"):
        r = client.get(path)
        assert r.status_code == 200
        assert r.json()["service"] == "quantum-v13-router"


def test_banks_list():
    r = client.get("/api/v13/banks")
    assert r.status_code == 200
    body = r.json()
    assert body["simulation"] is True
    assert body["count"] == 10


def test_get_bank():
    r = client.get("/api/v13/banks/BOFAUS3N")
    assert r.status_code == 200
    assert r.json()["koreVaultId"] == "BOA-QVAULT-002"
    assert client.get("/api/v13/banks/XXXXXX99").status_code == 404


def test_quote_records_nothing():
    r = client.get(
        "/api/v13/quote",
        params={
            "sender": "BOFAUS3N",
            "receiver": "EBILAEAD",
            "amount": "50000000",
            "collateral": "52500000",
        },
    )
    assert r.status_code == 200
    assert r.json()["state"] == "SETTLED"
    assert client.get("/api/v13/transactions").json()["count"] == 0


def test_settle_and_lookup():
    r = client.post(
        "/api/v13/settle",
        json={
            "sender": "BOFAUS3N",
            "receiver": "EBILAEAD",
            "amount": "50000000",
            "currency": "USD",
            "collateral": "52500000",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "SETTLED"
    assert body["simulation"] is True
    assert "x-correlation-id" in r.headers

    tx = client.get(f"/api/v13/transactions/{body['txId']}")
    assert tx.status_code == 200
    assert tx.json()["txId"] == body["txId"]


def test_settle_by_reference_and_account():
    r = client.post(
        "/api/v13/settle",
        json={
            "sender": "CHASUS33",
            "receiver": "MBTCPHMM",
            "amount": "10000000",
            "collateral": "10500000",
            "beneficiaryAccount": "KORECOLLECTIVE-KORECHAIN",
            "paymentReference": "PMT-2026-00417",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "SETTLED"
    assert body["txId"].startswith("KORE-REF-")
    assert body["beneficiaryAccount"] == "KORECOLLECTIVE-KORECHAIN"
    assert body["paymentReference"] == "PMT-2026-00417"


def test_settle_insufficient_collateral_fails():
    r = client.post(
        "/api/v13/settle",
        json={
            "sender": "BOFAUS3N",
            "receiver": "EBILAEAD",
            "amount": "50000000",
            "collateral": "100",
        },
    )
    assert r.json()["state"] == "FAILED"
