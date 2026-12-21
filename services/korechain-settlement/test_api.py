"""KoreChain — HTTP integration tests (FastAPI TestClient).

Run:
    cd services/korechain-settlement
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["executionMode"] == "propose-only"


def _tokenize() -> str:
    r = client.post("/api/v1/assets",
                    json={"asset_id": "USTB-2028", "symbol": "USTB", "decimals": 2,
                          "asset_class": "treasury", "issuer_kore_id": "issuer"})
    assert r.status_code == 200, r.text
    return r.json()["asset"]["aggregateId"]


def test_tokenization_and_compliance_transfer_over_http():
    aid = _tokenize()
    assert client.post(f"/api/v1/assets/{aid}/mint",
                       json={"holder": "issuer", "display_amount": "1000"}).status_code == 200
    # transfer requires an idempotency key (fail-closed)
    assert client.post(f"/api/v1/assets/{aid}/transfer",
                       json={"from_holder": "issuer", "to_holder": "bob",
                             "display_amount": "100"}).status_code == 400
    # transfer to non-allowlisted destination blocked by the destination guard
    r = client.post(f"/api/v1/assets/{aid}/transfer",
                    json={"from_holder": "issuer", "to_holder": "bob",
                          "display_amount": "100"},
                    headers={"X-Idempotency-Key": "t-1"})
    assert r.status_code == 403
    # allowlist then transfer
    client.post(f"/api/v1/assets/{aid}/allowlist", json={"holder": "bob", "allowed": True})
    r = client.post(f"/api/v1/assets/{aid}/transfer",
                    json={"from_holder": "issuer", "to_holder": "bob",
                          "display_amount": "100"},
                    headers={"X-Idempotency-Key": "t-2"})
    assert r.status_code == 200, r.text
    bal = client.get(f"/api/v1/assets/{aid}/balance/bob").json()
    assert bal["balance"]["display"] == "100.00"
    # replaying the same key+payload returns the stored response, no re-execution
    r2 = client.post(f"/api/v1/assets/{aid}/transfer",
                     json={"from_holder": "issuer", "to_holder": "bob",
                           "display_amount": "100"},
                     headers={"X-Idempotency-Key": "t-2"})
    assert r2.status_code == 200 and r2.json().get("replayed") is True
    # same key with a different payload conflicts (fail-closed)
    r3 = client.post(f"/api/v1/assets/{aid}/transfer",
                     json={"from_holder": "issuer", "to_holder": "bob",
                           "display_amount": "50"},
                     headers={"X-Idempotency-Key": "t-2"})
    assert r3.status_code == 409


def test_atomic_swap_propose_only_over_http():
    # two assets
    aid1 = _tokenize()
    r2 = client.post("/api/v1/assets",
                     json={"asset_id": "GLD-VAULT", "symbol": "GLD", "decimals": 4,
                           "asset_class": "precious_metal", "issuer_kore_id": "vault"})
    assert r2.status_code == 200

    r = client.post("/api/v1/swaps", json={
        "leg_a": {"asset": "USTB", "symbol": "USTB", "decimals": 2,
                  "display_amount": "100", "from_holder": "alice"},
        "leg_b": {"asset": "GLD", "symbol": "GLD", "decimals": 4,
                  "display_amount": "2", "from_holder": "bob"}})
    assert r.status_code == 200, r.text
    sid = r.json()["swap"]["aggregateId"]

    # cannot propose before both funded
    assert client.post(f"/api/v1/swaps/{sid}/propose-settlement").status_code == 409
    client.post(f"/api/v1/swaps/{sid}/fund", json={"leg": "a"})
    client.post(f"/api/v1/swaps/{sid}/fund", json={"leg": "b"})
    r = client.post(f"/api/v1/swaps/{sid}/propose-settlement")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["swap"]["state"] == "settlement_proposed"
    assert body["gatedExecution"]["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")

    trail = client.get(f"/api/v1/swaps/{sid}/audit").json()["events"]
    types = [e["eventType"] for e in trail]
    assert types == ["korenet.chain.swap_created.v1", "korenet.chain.swap_leg_funded.v1",
                     "korenet.chain.swap_leg_funded.v1",
                     "korenet.chain.swap_settlement_proposed.v1"]
