# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Tests for the signing portal — envelope store semantics + HTTP flow.

Auth is exercised the same way as the other portal suites: inject a signed-in
``session["user"]`` via ``client.session_transaction()``. The sovereign-signing
MCP is left unconfigured so signing events fall back to local SHA-256
attestation (the fail-open contract).
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("AUTH_SESSION_SECRET", "test-session-secret")
os.environ.pop("SIGNING_MCP_URL", None)


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNING_STORE_PATH", str(tmp_path / "envelopes.json"))
    import signing_store

    return signing_store.EnvelopeStore(str(tmp_path / "envelopes.json"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNING_STORE_PATH", str(tmp_path / "envelopes.json"))
    import app as portal
    import signing_store

    portal.STORE = signing_store.EnvelopeStore(str(tmp_path / "envelopes.json"))
    with portal.app.test_client() as c:
        yield c


def _login(client, email="signer@korenet.cloud", name="Kore Signer"):
    with client.session_transaction() as s:
        s["user"] = {
            "sub": "user-1",
            "name": name,
            "email": email,
            "roles": ["user"],
            "auth_method": "m365",
        }


# --------------------------------------------------------------------------- #
# Store
# ---------------------------------------------------------------------------


def test_create_envelope_and_outstanding(store):
    env = store.create_envelope(
        subject="Vault recon Q4",
        payload='{"instruction":"release","amount":"100"}',
        created_by={"name": "Creator", "email": "creator@korenet.cloud"},
        signers=[{"email": "signer@korenet.cloud"}, {"email": "second@korenet.cloud"}],
    )
    assert env["status"] == "sent"
    assert len(env["payloadSha256"]) == 64
    assert env["audit"][0]["event"] == "envelope.created"
    assert env["audit"][0]["chainHash"]

    outstanding = store.outstanding_for("signer@korenet.cloud")
    assert [e["id"] for e in outstanding] == [env["id"]]
    assert store.outstanding_for("nobody@korenet.cloud") == []


def test_create_envelope_validates(store):
    import signing_store

    with pytest.raises(signing_store.StoreError):
        store.create_envelope(
            subject="",
            payload="x",
            created_by={"email": "a@b.c"},
            signers=[{"email": "s@korenet.cloud"}],
        )
    with pytest.raises(signing_store.StoreError):
        store.create_envelope(
            subject="s",
            payload="x",
            created_by={"email": "a@b.c"},
            signers=[{"email": "not-an-email"}],
        )
    with pytest.raises(signing_store.StoreError):
        store.create_envelope(
            subject="s",
            payload="x",
            created_by={"email": "a@b.c"},
            signers=[{"email": "dup@x.io"}, {"email": "dup@x.io"}],
        )


def test_sign_and_complete(store):
    import signing_store

    env = store.create_envelope(
        subject="Two signers",
        payload="payload-body",
        created_by={"email": "creator@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}, {"email": "b@korenet.cloud"}],
    )

    def sig(email):
        return {
            "method": "typed",
            "value": email.split("@")[0],
            "payloadSha256": env["payloadSha256"],
            "signedAt": "2026-10-27T10:00:00+00:00",
            "signatureDigest": signing_store.signature_digest(
                payload_sha256=env["payloadSha256"],
                signer_email=email,
                method="typed",
                value=email.split("@")[0],
                ts="2026-10-27T10:00:00+00:00",
            ),
        }

    env = store.record_signature(
        envelope_id=env["id"],
        signer_email="a@korenet.cloud",
        signature=sig("a@korenet.cloud"),
    )
    assert env["status"] == "sent"  # one signer still pending

    # Duplicate signature is rejected.
    with pytest.raises(signing_store.StoreError):
        store.record_signature(
            envelope_id=env["id"],
            signer_email="a@korenet.cloud",
            signature=sig("a@korenet.cloud"),
        )

    # Non-signer is rejected.
    with pytest.raises(signing_store.StoreError):
        store.record_signature(
            envelope_id=env["id"],
            signer_email="intruder@korenet.cloud",
            signature=sig("intruder@korenet.cloud"),
        )

    env = store.record_signature(
        envelope_id=env["id"],
        signer_email="b@korenet.cloud",
        signature=sig("b@korenet.cloud"),
    )
    assert env["status"] == "completed"
    assert store.outstanding_for("b@korenet.cloud") == []

    chain = store.verify_audit_chain(env["id"])
    assert chain["ok"] is True
    events = [a["event"] for a in env["audit"]]
    assert "envelope.completed" in events


def test_one_of_three_quorum_completes_on_first_signature(store):
    import signing_store

    env = store.create_envelope(
        subject="EMP001 approval",
        payload="approval-payload",
        created_by={"email": "creator@korenet.cloud"},
        signers=[
            {"email": "zaheer@korenet.cloud"},
            {"email": "buddyf@korenet.cloud"},
            {"email": "bryan@korenet.cloud"},
        ],
        quorum_size=1,
    )
    assert env["quorumSize"] == 1

    sig = {
        "method": "typed",
        "value": "Bryan Wayne Maiden",
        "payloadSha256": env["payloadSha256"],
        "signedAt": "2026-12-13T21:00:00+00:00",
        "signatureDigest": signing_store.signature_digest(
            payload_sha256=env["payloadSha256"],
            signer_email="bryan@korenet.cloud",
            method="typed",
            value="Bryan Wayne Maiden",
            ts="2026-12-13T21:00:00+00:00",
        ),
    }
    env = store.record_signature(
        envelope_id=env["id"], signer_email="bryan@korenet.cloud", signature=sig
    )
    assert env["status"] == "completed"
    completed = [a for a in env["audit"] if a["event"] == "envelope.completed"][-1]
    assert completed["detail"]["quorumSize"] == 1
    assert completed["detail"]["signedCount"] == 1
    assert store.verify_audit_chain(env["id"])["ok"] is True


def test_create_envelope_rejects_invalid_quorum(store):
    import signing_store

    with pytest.raises(signing_store.StoreError):
        store.create_envelope(
            subject="bad quorum",
            payload="x",
            created_by={"email": "creator@korenet.cloud"},
            signers=[{"email": "a@korenet.cloud"}],
            quorum_size=2,
        )


def test_wrong_payload_hash_rejected(store):
    import signing_store

    env = store.create_envelope(
        subject="Hash check",
        payload="original",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    bad_sig = {
        "method": "typed",
        "value": "a",
        "payloadSha256": "0" * 64,  # not the envelope's hash
    }
    with pytest.raises(signing_store.StoreError):
        store.record_signature(
            envelope_id=env["id"], signer_email="a@korenet.cloud", signature=bad_sig
        )


def test_decline_and_void(store):
    import signing_store

    env = store.create_envelope(
        subject="Decline me",
        payload="x",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    env = store.record_decline(
        envelope_id=env["id"], signer_email="a@korenet.cloud", reason="wrong amount"
    )
    assert env["status"] == "declined"

    env2 = store.create_envelope(
        subject="Void me",
        payload="x",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    with pytest.raises(signing_store.StoreError):
        store.void_envelope(
            envelope_id=env2["id"], actor_email="not-creator@korenet.cloud"
        )
    env2 = store.void_envelope(envelope_id=env2["id"], actor_email="c@korenet.cloud")
    assert env2["status"] == "voided"


def test_persistence_roundtrip(tmp_path):
    import signing_store

    path = str(tmp_path / "e.json")
    s1 = signing_store.EnvelopeStore(path)
    env = s1.create_envelope(
        subject="durable",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    s2 = signing_store.EnvelopeStore(path)
    assert s2.get(env["id"])["subject"] == "durable"


# --------------------------------------------------------------------------- #
# HTTP
# ---------------------------------------------------------------------------


def test_health_unauthenticated(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.get_json()
    # KoreObservability owns /health when available; fall back to our own shape.
    assert body.get("serviceName", body.get("service")) == "signing-portal"


def test_ready_reports_store_readable(client):
    assert client.get("/health/ready").status_code == 200


def test_ready_fails_closed_when_store_unreadable(client, monkeypatch):
    import app as portal
    import signing_store

    def boom():
        raise signing_store.StoreError("store unreadable")

    monkeypatch.setattr(portal.STORE, "list_envelopes", boom)
    resp = client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.get_json()["status"] == "not-ready"


def test_dashboard_shows_outstanding(client):
    _login(client)
    resp = client.post(
        "/envelope/new",
        data={
            "subject": "Needs a signature",
            "payload": "transfer instruction 42",
            "signers": "signer@korenet.cloud",
            "creator_signature": "Kore Signer",
        },
    )
    assert resp.status_code in (302, 200), resp.data[:500]

    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Needs a signature" in resp.data
    assert b"Awaiting my signature" in resp.data


def test_new_envelope_http_accepts_one_signature_quorum(client):
    _login(client)
    resp = client.post(
        "/envelope/new",
        data={
            "subject": "EMP001 approval",
            "payload": "approval body",
            "signers": "zaheer@korenet.cloud,buddyf@korenet.cloud,bryan@korenet.cloud",
            "quorum_size": "1",
        },
    )
    assert resp.status_code == 302
    env = client.get("/api/envelopes").get_json()["envelopes"][0]
    assert env["quorumSize"] == 1
    assert len(env["signers"]) == 3

    detail = client.get(f"/envelope/{env['id']}")
    assert b"Approval quorum: 1 of 3 valid signature(s) required." in detail.data


def test_sign_flow_via_http(client):
    _login(client)
    client.post(
        "/envelope/new",
        data={
            "subject": "HTTP sign",
            "payload": "doc body",
            "signers": "signer@korenet.cloud",
        },
    )
    resp = client.get("/api/envelopes?scope=outstanding")
    env_id = resp.get_json()["envelopes"][0]["id"]
    payload_sha = resp.get_json()["envelopes"][0]["payloadSha256"]

    # Load detail — the sign form must render.
    detail = client.get(f"/envelope/{env_id}")
    assert b"Approve &amp; Sign" in detail.data or b"Approve & Sign" in detail.data

    resp = client.post(
        f"/envelope/{env_id}/sign",
        data={"typed_signature": "Kore Signer", "payload_sha256": payload_sha},
        follow_redirects=True,
    )
    assert resp.status_code == 200

    env = client.get(f"/api/envelopes/{env_id}").get_json()
    assert env["status"] == "completed"
    signer = env["signers"][0]
    assert signer["status"] == "signed"
    assert signer["signature"]["method"] == "typed"
    assert len(signer["signature"]["signatureDigest"]) == 64
    # MCP unconfigured → reported, not faked.
    assert signer["signature"]["sovereignStamp"]["stamped"] is False


def test_stale_payload_hash_blocked(client):
    _login(client)
    client.post(
        "/envelope/new",
        data={
            "subject": "stale hash",
            "payload": "v1",
            "signers": "signer@korenet.cloud",
        },
    )
    env_id = client.get("/api/envelopes?scope=outstanding").get_json()["envelopes"][0][
        "id"
    ]
    resp = client.post(
        f"/envelope/{env_id}/sign",
        data={"typed_signature": "x", "payload_sha256": "tampered"},
        follow_redirects=True,
    )
    assert b"Payload changed" in resp.data
    env = client.get(f"/api/envelopes/{env_id}").get_json()
    assert env["signers"][0]["status"] == "pending"


def test_non_party_forbidden(client):
    _login(client, email="creator@korenet.cloud")
    client.post(
        "/envelope/new",
        data={"subject": "private", "payload": "x", "signers": "other@korenet.cloud"},
    )
    env_id = client.get("/api/envelopes").get_json()["envelopes"][0]["id"]

    _login(client, email="unrelated@korenet.cloud")
    assert client.get(f"/envelope/{env_id}").status_code == 403
    assert client.get(f"/api/envelopes/{env_id}").status_code == 403


def test_api_scopes(client):
    _login(client)
    client.post(
        "/envelope/new",
        data={
            "subject": "scoped",
            "payload": "x",
            "signers": "signer@korenet.cloud,someone@korenet.cloud",
        },
    )
    out = client.get("/api/envelopes?scope=outstanding").get_json()
    assert out["count"] == 1
    sent = client.get("/api/envelopes?scope=sent").get_json()
    assert sent["count"] == 1
    mine = client.get("/api/envelopes").get_json()
    assert mine["count"] == 1
