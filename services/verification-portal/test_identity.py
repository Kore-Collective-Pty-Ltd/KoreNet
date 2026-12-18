"""Full behavioural tests for the Identity layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import identity as idn  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = idn._Store(tmp_path)
    app = Flask(__name__)
    idn.register_identity(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _identity(client, subject="ada@korenet.cloud"):
    return _post(
        client,
        "/api/id/identities",
        {"subject": subject, "name": "Ada", "country": "ZA"},
    ).get_json()["identity"]


def test_sovereign_identity(client):
    i = _identity(client)
    assert i["did"].startswith("did:kore:")
    assert i["status"] == "active"
    assert _post(client, "/api/id/identities", {}).status_code == 400


def test_digital_passport_signed(client):
    i = _identity(client)
    p = _post(
        client,
        f"/api/id/identities/{i['id']}/passport",
        {"claims": {"nationality": "ZA"}, "valid_days": 100},
    ).get_json()["passport"]
    assert p["signature"]
    assert p["expires_at"] > p["issued_at"]


def test_credential_issue_and_verify(client):
    i = _identity(client)
    vc = _post(
        client,
        f"/api/id/identities/{i['id']}/credentials",
        {"type": "KYCCredential", "claims": {"level": "enhanced"}},
    ).get_json()["credential"]
    v = client.get(f"/api/id/credentials/{vc['id']}/verify").get_json()
    assert v["valid"] is True


def test_wallet(client):
    i = _identity(client)
    _post(
        client, f"/api/id/identities/{i['id']}/credentials", {"type": "KYCCredential"}
    )
    _post(client, f"/api/id/identities/{i['id']}/passport", {})
    w = client.get(f"/api/id/identities/{i['id']}/wallet").get_json()
    assert w["counts"]["credentials"] == 1
    assert w["counts"]["passports"] == 1


def test_biometric_hash_only(client):
    i = _identity(client)
    _post(
        client, f"/api/id/identities/{i['id']}/biometric", {"template_hash": "abc123"}
    )
    ok = _post(
        client,
        f"/api/id/identities/{i['id']}/biometric/verify",
        {"template_hash": "abc123"},
    )
    assert ok.status_code == 200 and ok.get_json()["match"] is True
    bad = _post(
        client,
        f"/api/id/identities/{i['id']}/biometric/verify",
        {"template_hash": "wrong"},
    )
    assert bad.status_code == 403


def test_passkey(client):
    i = _identity(client)
    r = _post(
        client,
        f"/api/id/identities/{i['id']}/passkeys",
        {"credential_id": "cred1", "public_key": "pk1"},
    )
    assert r.status_code == 201
    # public_key must not be echoed back
    assert "public_key" not in r.get_json()["passkey"]
    lst = client.get(f"/api/id/identities/{i['id']}/passkeys").get_json()
    assert lst["count"] == 1


def test_fido2_assertion(client):
    i = _identity(client)
    _post(
        client,
        f"/api/id/identities/{i['id']}/fido2/register",
        {"credential_id": "authn1", "public_key": "PUBKEY"},
    )
    challenge = "chal-xyz"
    good_sig = idn._assertion_signature("PUBKEY", challenge)
    ok = _post(
        client,
        f"/api/id/identities/{i['id']}/fido2/assert",
        {"credential_id": "authn1", "challenge": challenge, "signature": good_sig},
    )
    assert ok.status_code == 200 and ok.get_json()["verified"] is True
    bad = _post(
        client,
        f"/api/id/identities/{i['id']}/fido2/assert",
        {"credential_id": "authn1", "challenge": challenge, "signature": "bogus"},
    )
    assert bad.status_code == 403


def test_delegated_authority(client):
    boss = _identity(client, "boss@korenet.cloud")
    agent = _identity(client, "agent@korenet.cloud")
    _post(
        client,
        f"/api/id/identities/{boss['id']}/delegate",
        {"to": agent["id"], "scope": ["approve.payments"], "valid_days": 5},
    )
    ok = client.get(
        f"/api/id/delegations/check?delegate={agent['id']}&scope=approve.payments"
    ).get_json()
    assert ok["authorized"] is True
    deny = client.get(
        f"/api/id/delegations/check?delegate={agent['id']}&scope=arm.launch"
    )
    assert deny.status_code == 403


def test_identity_graph(client):
    a = _identity(client, "a@korenet.cloud")
    b = _identity(client, "b@korenet.cloud")
    _post(
        client,
        "/api/id/graph/relate",
        {"source_id": a["id"], "target_id": b["id"], "relationship": "controls"},
    )
    g = client.get("/api/id/graph").get_json()
    assert g["node_count"] == 2 and g["edge_count"] == 1
    assert (
        _post(
            client, "/api/id/graph/relate", {"source_id": a["id"], "target_id": "nope"}
        ).status_code
        == 400
    )


def test_trust_framework_escalates(client):
    i = _identity(client)
    base = client.get(f"/api/id/identities/{i['id']}/trust").get_json()
    assert base["assurance_level"] == 1
    _post(
        client, f"/api/id/identities/{i['id']}/credentials", {"type": "KYCCredential"}
    )
    _post(client, f"/api/id/identities/{i['id']}/biometric", {"template_hash": "bio"})
    _post(
        client,
        f"/api/id/identities/{i['id']}/passkeys",
        {"credential_id": "c", "public_key": "p"},
    )
    full = client.get(f"/api/id/identities/{i['id']}/trust").get_json()
    assert full["assurance_level"] == 4
    assert full["trust_score"] == 100.0
