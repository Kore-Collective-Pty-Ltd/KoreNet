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


@pytest.mark.parametrize("status,payload", [
    (200, {"success": True, "approvals": []}),
    (200, {"success": True, "approvals": [{"requestId": "REQ-1"}]}),
])
def test_workflow_queue_uses_authenticated_user(monkeypatch, status, payload):
    import escrow_signoff
    from unittest.mock import Mock

    user = {"sub": "user-1", "email": "signer@korenet.cloud"}
    upstream = Mock(return_value=Mock(status_code=status, json=lambda: payload))
    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(escrow_signoff, "_request", upstream)
    result = escrow_signoff.fetch_pending_approvals(user)
    assert result == {"approvals": payload["approvals"], "error": None}
    upstream.assert_called_once_with("GET", "/api/approval/pending", user)


@pytest.mark.parametrize("status,payload", [
    (403, {}),
    (503, {}),
    (200, []),
    (200, {"success": False, "approvals": []}),
    (200, {"success": True, "approvals": [{}]}),
])
def test_workflow_queue_failure_is_not_reported_as_empty(monkeypatch, status, payload):
    import escrow_signoff
    from unittest.mock import Mock

    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(escrow_signoff, "_request", Mock(
        return_value=Mock(status_code=status, json=lambda: payload)))
    result = escrow_signoff.fetch_pending_approvals({"email": "signer@korenet.cloud"})
    assert result["error"]
    assert result["approvals"] == []


def test_workflow_queue_unconfigured_does_not_call_api(monkeypatch):
    import escrow_signoff
    from unittest.mock import Mock

    upstream = Mock()
    monkeypatch.setattr(escrow_signoff, "configured", lambda: False)
    monkeypatch.setattr(escrow_signoff, "_request", upstream)
    assert escrow_signoff.fetch_pending_approvals({})["error"]
    upstream.assert_not_called()


def test_workflow_queue_transport_failure(monkeypatch):
    import escrow_signoff
    import requests
    from unittest.mock import Mock

    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(escrow_signoff, "_request", Mock(side_effect=requests.Timeout()))
    assert escrow_signoff.fetch_pending_approvals({})["error"]


def test_dashboard_reports_workflow_queue_failure(client, monkeypatch):
    import escrow_signoff

    _login(client)
    monkeypatch.setattr(escrow_signoff, "fetch_queue", lambda user: {"settlements": []})
    monkeypatch.setattr(escrow_signoff, "fetch_pending_approvals", lambda user: {
        "approvals": [], "error": "Approval service unavailable",
    })
    response = client.get("/")
    assert b"Pending coverage cannot be verified" in response.data
    assert b"No workflow approvals returned" not in response.data


def test_dashboard_includes_workflow_queue(client, monkeypatch):
    import escrow_signoff

    _login(client)
    monkeypatch.setattr(escrow_signoff, "fetch_queue", lambda user: {"settlements": []})
    monkeypatch.setattr(escrow_signoff, "fetch_pending_approvals", lambda user: {
        "approvals": [{"requestId": "REQ-TEST-42", "paymentType": "<script>unsafe</script>",
                       "amount": 12, "currency": "ZAR", "currentVotes": 0, "requiredVotes": 2}],
        "error": None,
    })
    response = client.get("/")
    assert response.status_code == 200
    assert b"REQ-TEST-42" in response.data
    assert b"&lt;script&gt;unsafe&lt;/script&gt;" in response.data
    assert b"not a global inventory" in response.data


def _submission():
    return {"subject": "Approval review", "payload": '{"requestId":"R-1"}',
            "signers": [{"email": "guy@korenet.cloud"}], "quorum_size": 1}


def test_api_intake_is_idempotent_and_does_not_sign(client):
    _login(client)
    headers = {"Idempotency-Key": "request:R-1"}
    first = client.post("/api/envelopes", json=_submission(), headers=headers)
    second = client.post("/api/envelopes", json=_submission(), headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json["id"] == second.json["id"]
    detail = client.get("/api/envelopes/" + first.json["id"]).json
    assert detail["status"] == "sent"
    assert detail["createdBy"]["email"] == "signer@korenet.cloud"
    assert all(s["status"] == "pending" for s in detail["signers"])
    changed = dict(_submission(), payload="changed payload")
    assert client.post("/api/envelopes", json=changed, headers=headers).status_code == 409


@pytest.mark.parametrize("mutation", [
    {"created_by": {"email": "bryan@korenet.cloud"}},
    {"creator_signature": {"method": "forged"}},
    {"signers": [None]}, {"quorum_size": True}, {"payload": {}},
])
def test_api_intake_rejects_forgery_and_malformed_input(client, mutation):
    _login(client)
    spec = dict(_submission(), **mutation)
    response = client.post("/api/envelopes", json=spec, headers={"Idempotency-Key": "R-1"})
    assert response.status_code == 400


def test_api_intake_requires_key_and_authentication(client):
    unauthenticated = client.post("/api/envelopes", json=_submission(), headers={"Idempotency-Key": "R-1"})
    assert unauthenticated.status_code in (302, 401, 403)
    _login(client)
    assert client.post("/api/envelopes", json=_submission()).status_code == 400
    assert client.post("/api/envelopes", data={"subject": "bad"}).status_code == 415


def test_submission_retries_preserve_completed_state(store):
    spec = dict(_submission(), created_by={"email": "creator@korenet.cloud"}, idempotency_key="R-1")
    env = store.create_envelope(**spec)
    store._mutate(env["id"], lambda e: e.update(status="completed"))
    assert store.create_envelope(**spec)["status"] == "completed"
    assert len(store.list_envelopes()) == 1


def test_quorum_publisher_uses_safe_authenticated_intake(tmp_path, monkeypatch):
    import json
    import project_quorum_request as publisher
    from unittest.mock import Mock

    request_path = tmp_path / "request.json"
    request_path.write_text(json.dumps({
        "requestId": "R-1", "runbookId": "RB-1", "quorumPolicy": {"quorumSize": 1},
        "authorizedSigners": [{"signerId": "guy"}], "canonicalPayloadFields": ["requestId"],
    }), encoding="utf-8")
    post = Mock(return_value=Mock(status_code=200, json=lambda: {"id": "env_test"}))
    monkeypatch.setattr(publisher.requests, "post", post)
    assert publisher.publish_request(request_path, "https://signing.korenet.cloud", "test-token")["id"] == "env_test"
    assert post.call_args.kwargs["allow_redirects"] is False
    assert "created_by" not in post.call_args.kwargs["json"]
    assert post.call_args.kwargs["headers"]["Idempotency-Key"] == "quorum:R-1"
    with pytest.raises(ValueError):
        publisher.publish_request(request_path, "http://signing.korenet.cloud", "test-token")
    with pytest.raises(ValueError):
        publisher.publish_request(request_path, "https://signing.korenet.cloud", "")


def test_quorum_allowlist_excludes_unselected_files_and_rejects_escape(tmp_path):
    import json
    import project_quorum_request as publisher

    selected = tmp_path / "selected.json"
    selected.write_text("{}", encoding="utf-8")
    (tmp_path / "historical.json").write_text("{}", encoding="utf-8")
    allowlist = tmp_path / "allowlist.json"
    allowlist.write_text(json.dumps(["selected.json", "selected.json"]), encoding="utf-8")
    assert publisher.allowlisted_requests(allowlist) == [selected.resolve()]
    allowlist.write_text(json.dumps(["../outside.json"]), encoding="utf-8")
    with pytest.raises(ValueError):
        publisher.allowlisted_requests(allowlist)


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


def test_configured_quorum_completes_at_four_of_six(store):
    emails = [f"signer{i}@example.test" for i in range(6)]
    env = store.create_envelope(
        subject="Quorum",
        payload="payload",
        created_by={"email": "creator@example.test"},
        signers=[{"email": email} for email in emails],
        quorum_size=4,
    )
    assert env["quorumSize"] == 4
    for index, email in enumerate(emails[:4]):
        env = store.record_signature(
            envelope_id=env["id"],
            signer_email=email,
            signature={"payloadSha256": env["payloadSha256"]},
        )
        assert env["status"] == ("completed" if index == 3 else "sent")
    assert env["audit"][-1]["detail"]["quorumSize"] == 4
    assert env["audit"][-1]["detail"]["signedCount"] == 4
    assert store.verify_audit_chain(env["id"])["ok"] is True


@pytest.mark.parametrize("quorum", [0, 3])
def test_create_rejects_invalid_quorum(store, quorum):
    import signing_store

    with pytest.raises(signing_store.StoreError):
        store.create_envelope(
            subject="Quorum",
            payload="payload",
            created_by={"email": "creator@example.test"},
            signers=[{"email": "a@example.test"}, {"email": "b@example.test"}],
            quorum_size=quorum,
        )


def test_quorum_is_bound_to_idempotency_key(store):
    import signing_store

    spec = {
        "subject": "Quorum",
        "payload": "payload",
        "created_by": {"email": "creator@example.test"},
        "signers": [{"email": "a@example.test"}, {"email": "b@example.test"}],
        "idempotency_key": "request-1",
    }
    original = store.create_envelope(**spec, quorum_size=1)
    assert store.create_envelope(**spec, quorum_size=1)["id"] == original["id"]
    with pytest.raises(signing_store.StoreError, match="different request"):
        store.create_envelope(**spec, quorum_size=2)


def test_removing_signer_cannot_reduce_configured_quorum(store):
    import signing_store

    emails = [f"signer{i}@example.test" for i in range(5)]
    env = store.create_envelope(
        subject="Quorum",
        payload="payload",
        created_by={"email": "creator@example.test"},
        signers=[{"email": email} for email in emails],
        quorum_size=4,
    )
    env = store.record_signature(
        envelope_id=env["id"],
        signer_email=emails[0],
        signature={"payloadSha256": env["payloadSha256"]},
    )
    env = store.remove_signer(
        envelope_id=env["id"], signer_email=emails[4], actor_email="creator@example.test"
    )
    assert env["status"] == "sent"
    assert env["quorumSize"] == 4
    with pytest.raises(signing_store.StoreError, match="invalid quorum"):
        store.remove_signer(
            envelope_id=env["id"], signer_email=emails[3], actor_email="creator@example.test"
        )
    assert store.get(env["id"]) == env
    assert store.verify_audit_chain(env["id"])["ok"] is True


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


def test_remove_pending_signer_completes_when_rest_signed(store):
    import signing_store

    env = store.create_envelope(
        subject="Roster change",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}, {"email": "gone@korenet.cloud"}],
    )
    store.record_signature(
        envelope_id=env["id"],
        signer_email="a@korenet.cloud",
        signature={"method": "typed", "value": "a", "payloadSha256": env["payloadSha256"]},
    )
    env = store.remove_signer(
        envelope_id=env["id"], signer_email="gone@korenet.cloud",
        actor_email="owner@korenet.cloud", reason="removed from roster",
    )
    assert [s["email"] for s in env["signers"]] == ["a@korenet.cloud"]
    assert env["status"] == "completed"
    assert [a["event"] for a in env["audit"]][-2:] == [
        "envelope.signer_removed", "envelope.completed"]
    assert store.verify_audit_chain(env["id"])["ok"] is True

    # Signed signers and the last signer cannot be removed.
    env2 = store.create_envelope(
        subject="Guarded", payload="p", created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    with pytest.raises(signing_store.StoreError):
        store.remove_signer(envelope_id=env2["id"], signer_email="a@korenet.cloud",
                            actor_email="owner@korenet.cloud")
    with pytest.raises(signing_store.StoreError):
        store.remove_signer(envelope_id=env["id"], signer_email="a@korenet.cloud",
                            actor_email="owner@korenet.cloud")


def test_rename_signer_is_audited(store):
    env = store.create_envelope(
        subject="Names", payload="p", created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "buddyf@korenet.cloud", "name": "Buddyf"}],
    )
    env = store.rename_signer(envelope_id=env["id"], signer_email="buddyf@korenet.cloud",
                              name="Buddy Ford", actor_email="owner@korenet.cloud")
    assert env["signers"][0]["name"] == "Buddy Ford"
    assert env["audit"][-1]["detail"] == {
        "signer": "buddyf@korenet.cloud", "previousName": "Buddyf", "name": "Buddy Ford"}
    assert store.verify_audit_chain(env["id"])["ok"] is True


def test_maintain_signers_plan_targets_only_pending_envelopes(store):
    import maintain_signers

    open_env = store.create_envelope(
        subject="Open", payload="p", created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "guy@korenet.cloud", "name": "Guy"},
                 {"email": "luke.maiden@korenet.cloud"}],
    )
    closed = store.create_envelope(
        subject="Closed", payload="p", created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "luke.maiden@korenet.cloud"}],
    )
    store.void_envelope(envelope_id=closed["id"], actor_email="c@korenet.cloud")

    actions = maintain_signers.plan(
        store, {"luke.maiden@korenet.cloud"}, {"guy@korenet.cloud": "Guy Vandal"})
    assert {(a["op"], a["envelopeId"], a["signer"]) for a in actions} == {
        ("rename", open_env["id"], "guy@korenet.cloud"),
        ("remove", open_env["id"], "luke.maiden@korenet.cloud"),
    }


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
