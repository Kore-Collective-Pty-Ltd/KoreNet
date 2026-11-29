"""
End-to-end tests for the MorrisonBank neobank (services/morrisonbank).

Covers the full customer journey through the JSON API and the double-entry
ledger invariants in the domain core:

  register -> login -> deposit -> open account -> transfer -> add payee ->
  pay payee -> issue card -> card spend -> freeze -> transactions.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MB_DIR = os.path.join(REPO_ROOT, "services", "morrisonbank")


def _load(name: str):
    if MB_DIR not in sys.path:
        sys.path.insert(0, MB_DIR)
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(MB_DIR, f"{name}.py")
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mbapp():
    os.environ["MORRISONBANK_ENV"] = "test"
    os.environ["MORRISONBANK_COOKIE_SECURE"] = "0"
    _load("bank_core")
    _load("ui")
    app_mod = _load("app")
    app_mod.app.config.update(TESTING=True)
    return app_mod


@pytest.fixture()
def client(mbapp):
    return mbapp.app.test_client()


@pytest.fixture()
def core(mbapp):
    return sys.modules["bank_core"]


# ?? money helpers ????????????????????????????????????????????????????????????


def test_to_minor_rejects_bad_amounts(core):
    assert core.to_minor("100.50", "ZAR") == 10050
    assert core.to_minor("0.01", "USD") == 1
    for bad in ["-5", "0", "abc", "1.234", "", None]:
        with pytest.raises(core.ValidationError):
            core.to_minor(bad, "ZAR")


def test_luhn_pan_is_valid(core):
    pan = core._generate_pan()
    assert len(pan) == 16 and pan.isdigit()
    # Luhn validation
    digits = [int(d) for d in pan]
    total = sum(digits[-1::-2]) + sum(
        (d * 2 - 9 if d * 2 > 9 else d * 2) for d in digits[-2::-2]
    )
    assert total % 10 == 0


# ?? full API journey ?????????????????????????????????????????????????????????


def _auth(client, token):
    return {"Authorization": f"Bearer {token}"}


def test_full_customer_journey(client):
    # Register
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ada@example.com",
            "password": "supersecret1",
            "full_name": "Ada Lovelace",
            "currency": "ZAR",
        },
    )
    assert r.status_code == 201, r.get_json()
    body = r.get_json()
    token = body["access_token"]
    assert len(body["accounts"]) == 2
    assert body["card"]["masked_pan"].endswith(body["card"]["last4"])
    # PAN must be masked in API output
    assert "*" in body["card"]["pan"]
    current = next(a for a in body["accounts"] if a["type"] == "current")
    savings = next(a for a in body["accounts"] if a["type"] == "savings")

    # Duplicate registration is rejected
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "ada@example.com",
                "password": "supersecret1",
                "full_name": "Ada",
            },
        ).status_code
        == 409
    )

    # Login
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": "supersecret1"},
    )
    assert r.status_code == 200
    token = r.get_json()["access_token"]

    # Bad password rejected
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": "ada@example.com", "password": "wrong"}
        ).status_code
        == 401
    )

    # Unauthenticated access blocked
    assert client.get("/api/v1/me").status_code == 401

    # Deposit (simulated funding)
    r = client.post(
        "/api/v1/deposits",
        headers=_auth(client, token),
        json={"account_id": current["id"], "amount": "5000.00"},
    )
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["account"]["balance_minor"] == 500000

    # Insufficient funds rejected
    r = client.post(
        "/api/v1/transfers",
        headers=_auth(client, token),
        json={
            "from_account_id": current["id"],
            "to_account_id": savings["id"],
            "amount": "999999",
        },
    )
    assert r.status_code == 422

    # Transfer to savings
    r = client.post(
        "/api/v1/transfers",
        headers=_auth(client, token),
        json={
            "from_account_id": current["id"],
            "to_account_id": savings["id"],
            "amount": "1500.00",
            "description": "Savings",
        },
    )
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["from_account"]["balance_minor"] == 350000
    assert r.get_json()["to_account"]["balance_minor"] == 150000

    # Add payee + pay
    r = client.post(
        "/api/v1/payees",
        headers=_auth(client, token),
        json={
            "name": "Acme",
            "account_number": "1234567890",
            "bank_name": "FNB",
            "branch_code": "250655",
            "currency": "ZAR",
        },
    )
    assert r.status_code == 201
    payee_id = r.get_json()["payee"]["id"]

    r = client.post(
        "/api/v1/payments",
        headers=_auth(client, token),
        json={
            "from_account_id": current["id"],
            "payee_id": payee_id,
            "amount": "500.00",
        },
    )
    assert r.status_code == 201, r.get_json()
    # truth-wave a6578f7d37: funds settle to internal treasury only; the
    # payee credit is not evidenced, so the honest status is intermediate.
    assert r.get_json()["status"] == "internal_settlement_pending_payee_credit"
    assert r.get_json()["beneficiary_credit"] == "NOT_EVIDENCED"
    assert r.get_json()["account"]["balance_minor"] == 300000

    # Issue + use + freeze card
    r = client.post(
        "/api/v1/cards",
        headers=_auth(client, token),
        json={"account_id": current["id"], "type": "virtual"},
    )
    assert r.status_code == 201
    card_id = r.get_json()["card"]["id"]

    r = client.post(
        f"/api/v1/cards/{card_id}/spend",
        headers=_auth(client, token),
        json={"amount": "120.00", "merchant": "Coffee Co"},
    )
    assert r.status_code == 201
    assert r.get_json()["account"]["balance_minor"] == 288000

    r = client.patch(
        f"/api/v1/cards/{card_id}",
        headers=_auth(client, token),
        json={"status": "frozen"},
    )
    assert r.status_code == 200 and r.get_json()["card"]["status"] == "frozen"

    # Frozen card cannot spend
    assert (
        client.post(
            f"/api/v1/cards/{card_id}/spend",
            headers=_auth(client, token),
            json={"amount": "10", "merchant": "X"},
        ).status_code
        == 409
    )

    # Transactions present and ordered
    r = client.get("/api/v1/transactions", headers=_auth(client, token))
    assert r.status_code == 200
    txns = r.get_json()["transactions"]
    cats = {t["category"] for t in txns}
    assert {"deposit", "transfer", "payment", "card"}.issubset(cats)


def test_ledger_stays_balanced(core):
    bank = core.Bank()
    reg = bank.register_customer(
        "zoe@example.com", "password123", "Zoe Q", currency="USD"
    )
    cur = next(a for a in reg["accounts"] if a["type"] == "current")
    sav = next(a for a in reg["accounts"] if a["type"] == "savings")
    cid = reg["customer"]["id"]
    bank.deposit(cid, cur["id"], "1000")
    bank.transfer(cid, cur["id"], sav["id"], "250")
    payee = bank.add_payee(cid, "Bob", "999", "Bank", currency="USD")
    bank.pay_payee(cid, cur["id"], payee.id, "100")
    assert bank.ledger_is_balanced()
    # Customer net worth equals total deposited minus outbound payment
    nw = bank.net_worth(cid)
    assert nw["by_currency"]["USD"]["minor"] == 90000  # 1000 - 100 outbound


def test_health_and_ready(client):
    assert client.get("/health").status_code == 200
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.get_json()["ledger_balanced"] is True


def test_cross_currency_transfer_rejected(core):
    bank = core.Bank()
    reg = bank.register_customer("c@x.com", "password123", "C", currency="ZAR")
    cid = reg["customer"]["id"]
    usd = bank.open_account(cid, "USD wallet", "current", "USD")
    cur = next(a for a in reg["accounts"] if a["type"] == "current")
    bank.deposit(cid, cur["id"], "100")
    with pytest.raises(core.ValidationError):
        bank.transfer(cid, cur["id"], usd.id, "10")
