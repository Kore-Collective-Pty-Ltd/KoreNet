"""Full behavioural tests for the Mobile layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import mobile as mob  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = mob._Store(tmp_path)
    app = Flask(__name__)
    mob.register_mobile(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _device(client, device_id="dev-1", platform="android", user="u@k"):
    return _post(
        client,
        "/api/mobile/devices",
        {"device_id": device_id, "platform": platform, "user": user, "model": "Pixel"},
    ).get_json()


def test_device_registration_android_ios(client):
    assert _device(client, "a1", "android")["device"]["platform"] == "android"
    assert _device(client, "i1", "ios")["device"]["platform"] == "ios"
    assert (
        _post(
            client, "/api/mobile/devices", {"device_id": "x", "platform": "symbian"}
        ).status_code
        == 400
    )
    lst = client.get("/api/mobile/devices?user=u@k").get_json()
    assert lst["count"] == 2


def test_push_notifications(client):
    _device(client, "d1")
    _post(
        client,
        "/api/mobile/push/register",
        {"device_id": "d1", "push_token": "tok-123", "user": "u@k"},
    )
    r = _post(
        client,
        "/api/mobile/push/send",
        {"user": "u@k", "title": "Payment received", "body": "ZAR 1,000"},
    )
    assert r.status_code == 201
    assert r.get_json()["targets"] == 1
    assert "record-only" in r.get_json()["note"]


def test_mobile_wallet_pci_safe(client):
    ok = _post(
        client,
        "/api/mobile/wallet/card",
        {"user": "u@k", "last4": "4242", "balance": "1500.50", "currency": "USD"},
    )
    assert ok.status_code == 201
    assert ok.get_json()["card"]["masked_pan"].endswith("4242")
    # full PAN rejected
    assert (
        _post(
            client,
            "/api/mobile/wallet/card",
            {"user": "u@k", "last4": "4111111111111111"},
        ).status_code
        == 400
    )
    w = client.get("/api/mobile/wallet?user=u@k").get_json()
    assert w["balances"]["USD"] == "1500.50"


def test_mobile_identity_session_device_bound(client):
    # session requires a registered device -> fail-closed
    assert (
        _post(
            client,
            "/api/mobile/identity/session",
            {"device_id": "ghost", "user": "u@k"},
        ).status_code
        == 403
    )
    _device(client, "d9")
    s = _post(
        client, "/api/mobile/identity/session", {"device_id": "d9", "user": "u@k"}
    ).get_json()
    v = _post(client, "/api/mobile/identity/verify", {"token": s["token"]})
    assert v.status_code == 200 and v.get_json()["valid"] is True
    assert (
        _post(client, "/api/mobile/identity/verify", {"token": "bogus"}).status_code
        == 403
    )


def test_mobile_crm(client):
    _post(
        client,
        "/api/mobile/crm",
        {"user": "u@k", "subject": "Called client", "note": "follow up"},
    )
    feed = client.get("/api/mobile/crm?user=u@k").get_json()
    assert feed["count"] == 1


def test_mobile_ncd(client):
    _post(
        client,
        "/api/mobile/ncd",
        {
            "user": "u@k",
            "isin": "xs1234567890",
            "bank": "Investec",
            "face_value": "1000000",
        },
    )
    lst = client.get("/api/mobile/ncd?user=u@k").get_json()
    assert lst["count"] == 1
    assert lst["instruments"][0]["isin"] == "XS1234567890"
    assert lst["total_face_value"] == "1000000.00"


def test_offline_sync(client):
    _post(client, "/api/mobile/sync/queue", {"device_id": "d1", "action": "save"})
    _post(client, "/api/mobile/sync/queue", {"device_id": "d1", "action": "read"})
    s = _post(client, "/api/mobile/sync", {"device_id": "d1"}).get_json()
    assert s["replayed"] == 2


def test_mobile_fleet_console(client):
    _device(client, "a1", "android")
    _device(client, "i1", "ios")
    f = client.get("/api/mobile/fleet").get_json()
    assert f["posture"] == "operational"
    assert f["android"] == 1 and f["ios"] == 1


def test_secure_mobile_vault(client):
    r = _post(
        client,
        "/api/mobile/vault",
        {"user": "u@k", "label": "seed", "secret_ref": "super-secret-phrase"},
    )
    assert r.status_code == 201
    item = r.get_json()["item"]
    # secret never stored in clear
    assert "super-secret-phrase" not in json.dumps(item)
    assert item["masked"].endswith("rase")
    v = _post(
        client,
        f"/api/mobile/vault/{item['id']}/verify",
        {"secret_ref": "super-secret-phrase"},
    )
    assert v.status_code == 200 and v.get_json()["match"] is True
    bad = _post(
        client, f"/api/mobile/vault/{item['id']}/verify", {"secret_ref": "wrong"}
    )
    assert bad.status_code == 403


def test_vault_and_wallet_listing(client):
    _post(
        client,
        "/api/mobile/vault",
        {"user": "u@k", "label": "note1", "secret_ref": "abcdef"},
    )
    assert client.get("/api/mobile/vault?user=u@k").get_json()["count"] == 1
