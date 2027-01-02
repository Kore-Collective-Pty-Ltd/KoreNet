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
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: None)
    monkeypatch.setattr(
        portal.escrow_signoff, "fetch_pending_approvals", lambda user: []
    )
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


@pytest.mark.parametrize(
    "status,payload",
    [
        (200, {"success": True, "approvals": []}),
        (200, {"success": True, "approvals": [{"requestId": "REQ-1"}]}),
    ],
)
def test_workflow_queue_uses_authenticated_user(monkeypatch, status, payload):
    from unittest.mock import Mock

    import escrow_signoff

    user = {"sub": "user-1", "email": "signer@korenet.cloud"}
    upstream = Mock(return_value=Mock(status_code=status, json=lambda: payload))
    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(escrow_signoff, "_request", upstream)
    result = escrow_signoff.fetch_pending_approvals(user)
    assert result == {"approvals": payload["approvals"], "error": None}
    upstream.assert_called_once_with("GET", "/api/approval/pending", user)


def test_malformed_portal_key_preserves_assigned_queue(monkeypatch):
    from unittest.mock import Mock

    import escrow_signoff

    user = {"sub": "user-1", "email": "reviewer@example.test"}
    payload = {"success": True, "approvals": [{"requestId": "synthetic-assigned"}]}
    upstream = Mock(return_value=Mock(status_code=200, json=lambda: payload))
    monkeypatch.setenv("SIGNING_APPROVAL_PRIVATE_KEY", "invalid-test-key")
    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(
        escrow_signoff.approval_policy, "operator", lambda user: user["email"]
    )
    monkeypatch.setattr(escrow_signoff, "_request", upstream)
    assert escrow_signoff.fetch_pending_approvals(user) == {
        "approvals": payload["approvals"],
        "error": None,
    }
    upstream.assert_called_once_with("GET", "/api/approval/pending", user)


@pytest.mark.parametrize(
    "status,payload",
    [
        (403, {}),
        (503, {}),
        (200, []),
        (200, {"success": False, "approvals": []}),
        (200, {"success": True, "approvals": [{}]}),
    ],
)
def test_workflow_queue_failure_is_not_reported_as_empty(monkeypatch, status, payload):
    from unittest.mock import Mock

    import escrow_signoff

    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(
        escrow_signoff,
        "_request",
        Mock(return_value=Mock(status_code=status, json=lambda: payload)),
    )
    result = escrow_signoff.fetch_pending_approvals({"email": "signer@korenet.cloud"})
    assert result["error"]
    assert result["approvals"] == []


def test_workflow_queue_unconfigured_does_not_call_api(monkeypatch):
    from unittest.mock import Mock

    import escrow_signoff

    upstream = Mock()
    monkeypatch.setattr(escrow_signoff, "configured", lambda: False)
    monkeypatch.setattr(escrow_signoff, "_request", upstream)
    assert escrow_signoff.fetch_pending_approvals({})["error"]
    upstream.assert_not_called()


def test_workflow_queue_transport_failure(monkeypatch):
    from unittest.mock import Mock

    import escrow_signoff
    import requests

    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    monkeypatch.setattr(
        escrow_signoff, "_request", Mock(side_effect=requests.Timeout())
    )
    assert escrow_signoff.fetch_pending_approvals({})["error"]


def test_dashboard_reports_workflow_queue_failure(client, monkeypatch):
    import escrow_signoff

    _login(client)
    monkeypatch.setattr(escrow_signoff, "fetch_queue", lambda user: {"settlements": []})
    monkeypatch.setattr(
        escrow_signoff,
        "fetch_pending_approvals",
        lambda user: {
            "approvals": [],
            "error": "Approval service unavailable",
        },
    )
    response = client.get("/")
    assert b"Pending coverage cannot be verified" in response.data
    assert b"No workflow approvals returned" not in response.data


def test_dashboard_includes_workflow_queue(client, monkeypatch):
    import escrow_signoff

    _login(client)
    monkeypatch.setattr(escrow_signoff, "fetch_queue", lambda user: {"settlements": []})
    monkeypatch.setattr(
        escrow_signoff,
        "fetch_pending_approvals",
        lambda user: {
            "approvals": [
                {
                    "requestId": "REQ-TEST-42",
                    "paymentType": "<script>unsafe</script>",
                    "amount": 12,
                    "currency": "ZAR",
                    "currentVotes": 0,
                    "requiredVotes": 2,
                }
            ],
            "error": None,
        },
    )
    response = client.get("/")
    assert response.status_code == 200
    assert b"REQ-TEST-42" in response.data
    assert b"&lt;script&gt;unsafe&lt;/script&gt;" in response.data
    assert b"not a global inventory" in response.data


def _submission():
    return {
        "subject": "Approval review",
        "payload": '{"requestId":"R-1"}',
        "signers": [{"email": "guy@korenet.cloud"}],
        "quorum_size": 1,
    }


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
    assert (
        client.post("/api/envelopes", json=changed, headers=headers).status_code == 409
    )


@pytest.mark.parametrize(
    "mutation",
    [
        {"created_by": {"email": "bryan@korenet.cloud"}},
        {"creator_signature": {"method": "forged"}},
        {"signers": [None]},
        {"quorum_size": True},
        {"payload": {}},
    ],
)
def test_api_intake_rejects_forgery_and_malformed_input(client, mutation):
    _login(client)
    spec = dict(_submission(), **mutation)
    response = client.post(
        "/api/envelopes", json=spec, headers={"Idempotency-Key": "R-1"}
    )
    assert response.status_code == 400


def test_api_intake_requires_key_and_authentication(client):
    unauthenticated = client.post(
        "/api/envelopes", json=_submission(), headers={"Idempotency-Key": "R-1"}
    )
    assert unauthenticated.status_code in (302, 401, 403)
    _login(client)
    assert client.post("/api/envelopes", json=_submission()).status_code == 400
    assert client.post("/api/envelopes", data={"subject": "bad"}).status_code == 415


def test_submission_retries_preserve_completed_state(store):
    spec = dict(
        _submission(),
        created_by={"email": "creator@korenet.cloud"},
        idempotency_key="R-1",
    )
    env = store.create_envelope(**spec)
    store._mutate(env["id"], lambda e: e.update(status="completed"))
    assert store.create_envelope(**spec)["status"] == "completed"
    assert len(store.list_envelopes()) == 1


def test_quorum_publisher_uses_safe_authenticated_intake(tmp_path, monkeypatch):
    import json
    from unittest.mock import Mock

    import project_quorum_request as publisher

    request_path = tmp_path / "request.json"
    request_path.write_text(
        json.dumps(
            {
                "requestId": "R-1",
                "runbookId": "RB-1",
                "quorumPolicy": {"quorumSize": 1},
                "authorizedSigners": [
                    {
                        "signerId": "guy",
                        "publicKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                    }
                ],
                "canonicalPayloadFields": ["requestId"],
            }
        ),
        encoding="utf-8",
    )
    post = Mock(return_value=Mock(status_code=200, json=lambda: {"id": "env_test"}))
    monkeypatch.setattr(publisher.requests, "post", post)
    assert (
        publisher.publish_request(
            request_path, "https://signing.korenet.cloud", "test-token"
        )["id"]
        == "env_test"
    )
    assert post.call_args.kwargs["allow_redirects"] is False
    assert "created_by" not in post.call_args.kwargs["json"]
    assert post.call_args.kwargs["headers"]["Idempotency-Key"] == "quorum:R-1"
    with pytest.raises(ValueError):
        publisher.publish_request(
            request_path, "http://signing.korenet.cloud", "test-token"
        )
    with pytest.raises(ValueError):
        publisher.publish_request(request_path, "https://signing.korenet.cloud", "")


def test_quorum_allowlist_excludes_unselected_files_and_rejects_escape(tmp_path):
    import json

    import project_quorum_request as publisher

    selected = tmp_path / "selected.json"
    selected.write_text("{}", encoding="utf-8")
    (tmp_path / "historical.json").write_text("{}", encoding="utf-8")
    allowlist = tmp_path / "allowlist.json"
    allowlist.write_text(
        json.dumps(["selected.json", "selected.json"]), encoding="utf-8"
    )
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
        envelope_id=env["id"],
        signer_email=emails[4],
        actor_email="creator@example.test",
    )
    assert env["status"] == "sent"
    assert env["quorumSize"] == 4
    with pytest.raises(signing_store.StoreError, match="invalid quorum"):
        store.remove_signer(
            envelope_id=env["id"],
            signer_email=emails[3],
            actor_email="creator@example.test",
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
        signature={
            "method": "typed",
            "value": "a",
            "payloadSha256": env["payloadSha256"],
        },
    )
    env = store.remove_signer(
        envelope_id=env["id"],
        signer_email="gone@korenet.cloud",
        actor_email="owner@korenet.cloud",
        reason="removed from roster",
    )
    assert [s["email"] for s in env["signers"]] == ["a@korenet.cloud"]
    assert env["status"] == "completed"
    assert [a["event"] for a in env["audit"]][-2:] == [
        "envelope.signer_removed",
        "envelope.completed",
    ]
    assert store.verify_audit_chain(env["id"])["ok"] is True

    # Signed signers and the last signer cannot be removed.
    env2 = store.create_envelope(
        subject="Guarded",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "a@korenet.cloud"}],
    )
    with pytest.raises(signing_store.StoreError):
        store.remove_signer(
            envelope_id=env2["id"],
            signer_email="a@korenet.cloud",
            actor_email="owner@korenet.cloud",
        )
    with pytest.raises(signing_store.StoreError):
        store.remove_signer(
            envelope_id=env["id"],
            signer_email="a@korenet.cloud",
            actor_email="owner@korenet.cloud",
        )


def test_rename_signer_is_audited(store):
    env = store.create_envelope(
        subject="Names",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "buddyf@korenet.cloud", "name": "Buddyf"}],
    )
    env = store.rename_signer(
        envelope_id=env["id"],
        signer_email="buddyf@korenet.cloud",
        name="Buddy Ford",
        actor_email="owner@korenet.cloud",
    )
    assert env["signers"][0]["name"] == "Buddy Ford"
    assert env["audit"][-1]["detail"] == {
        "signer": "buddyf@korenet.cloud",
        "previousName": "Buddyf",
        "name": "Buddy Ford",
    }
    assert store.verify_audit_chain(env["id"])["ok"] is True


def test_maintain_signers_plan_targets_only_pending_envelopes(store):
    import maintain_signers

    open_env = store.create_envelope(
        subject="Open",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[
            {"email": "guy@korenet.cloud", "name": "Guy"},
            {"email": "luke.maiden@korenet.cloud"},
        ],
    )
    closed = store.create_envelope(
        subject="Closed",
        payload="p",
        created_by={"email": "c@korenet.cloud"},
        signers=[{"email": "luke.maiden@korenet.cloud"}],
    )
    store.void_envelope(envelope_id=closed["id"], actor_email="c@korenet.cloud")

    actions = maintain_signers.plan(
        store, {"luke.maiden@korenet.cloud"}, {"guy@korenet.cloud": "Guy Vandal"}
    )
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


def test_ready_reports_store_readable(client, monkeypatch):
    monkeypatch.delenv("SIGNING_APPROVAL_PRIVATE_KEY", raising=False)
    monkeypatch.delenv("IRON_SHEIKH_APPROVAL_PUBLIC_KEY", raising=False)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.get_json()["internalApproval"] == {
        "portalKey": "missing",
        "agentKey": "missing",
        "keySeparation": "unverified",
        "apiTrust": "unverified",
    }


def test_ready_reports_invalid_approval_key_without_leaking_material(
    client, monkeypatch
):
    monkeypatch.setenv("SIGNING_APPROVAL_PRIVATE_KEY", "malformed-test-key")
    monkeypatch.delenv("IRON_SHEIKH_APPROVAL_PUBLIC_KEY", raising=False)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.get_json()["internalApproval"]["portalKey"] == "invalid"
    assert "malformed-test-key" not in response.get_data(as_text=True)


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


@pytest.mark.parametrize(
    "cookie_state,returned_state,expected",
    [
        ("newer-state", "older-state", 200),
        ("older-state", "older-state", 200),
        (None, "older-state", 200),
        ("newer-state", "unknown-state", 302),
        ("newer-state", "", 302),
    ],
)
def test_oauth_callback_matches_flow_by_returned_state(
    monkeypatch, tmp_path, cookie_state, returned_state, expected
):
    from flask import Flask

    import korenet_auth as auth

    monkeypatch.setenv("AZURE_TENANT_ID", "test-tenant")
    monkeypatch.setenv("M365_CLIENT_ID", "test-client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(auth, "_OAUTH_FLOW_DIR", str(tmp_path / "flows"))
    monkeypatch.setattr(auth, "_store_login_ticket", lambda *args: None)
    exchanges = []

    class FakeMsal:
        def acquire_token_by_auth_code_flow(self, flow, arguments):
            exchanges.append(flow["state"])
            if flow["state"] != arguments.get("state"):
                raise ValueError("Invalid state")
            return {
                "id_token_claims": {
                    "oid": "test-user",
                    "tid": "test-tenant",
                    "preferred_username": "owner@example.test",
                }
            }

    monkeypatch.setattr(auth, "_build_msal_app", lambda *args: FakeMsal())
    test_app = Flask("signing-oauth-regression")
    auth.register_auth(test_app, service_name="signing-test")
    auth._store_oauth_flow(
        "older-state", {"state": "older-state", "code_verifier": "old-verifier"}
    )
    with test_app.test_client() as browser:
        if cookie_state:
            with browser.session_transaction(
                base_url="https://signing.korenet.cloud"
            ) as state:
                state["auth_code_flow"] = {"state": cookie_state}
        response = browser.get(
            "/auth/callback",
            query_string={"state": returned_state, "code": "fake-code"},
            base_url="https://signing.korenet.cloud",
        )
        assert response.status_code == expected
        if expected == 200:
            assert exchanges == [returned_state]
            assert auth._load_oauth_flow(returned_state) is None
        else:
            assert not exchanges
        if cookie_state and cookie_state != returned_state:
            with browser.session_transaction(
                base_url="https://signing.korenet.cloud"
            ) as state:
                assert state["auth_code_flow"]["state"] == cookie_state


def _prepare_bulk(client, kinds=None):
    import re
    from html import unescape

    import app as portal

    page = client.get("/bulk")
    assert page.status_code == 200
    tokens = [
        unescape(value)
        for value in re.findall(r'name="selection" value="([^"]+)"', page.text)
    ]
    if kinds:
        tokens = [token for token in tokens if portal._forms().loads(token)[1] in kinds]
    preview = client.post("/bulk/review", data={"selection": tokens})
    assert preview.status_code == 200
    batch = list(portal.STORE._read()["batches"].values())[-1]
    token = unescape(re.search(r'name="token" value="([^"]+)"', preview.text).group(1))
    return batch, {
        "token": token,
        "reason": "Reviewed selected requests",
        "typed_signature": "Kore Signer",
        "consent": "yes",
    }


def test_bulk_sign_once_and_replay_does_not_resign(client):
    import app as portal

    _login(client)
    for i in range(2):
        portal.STORE.create_envelope(
            subject=f"bulk-{i}",
            payload=f"payload-{i}",
            created_by={"email": "creator@example.test"},
            signers=[{"email": "signer@korenet.cloud"}],
        )
    batch, form = _prepare_bulk(client, {"envelope-sign"})
    assert all(row["status"] == "sent" for row in portal.STORE.list_envelopes())
    response = client.post(f"/bulk/{batch['id']}/confirm", data=form)
    assert response.status_code == 302
    assert all(row["status"] == "completed" for row in portal.STORE.list_envelopes())
    before = portal.STORE.list_envelopes()
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    assert portal.STORE.list_envelopes() == before
    results = portal.STORE.get_batch(batch["id"], "user-1")
    assert results["status"] == "complete"
    assert [row["status"] for row in results["results"]] == ["RECORDED", "RECORDED"]


def test_bulk_changed_item_is_skipped_and_new_hidden_item_is_not_added(client):
    import app as portal

    _login(client)
    env = portal.STORE.create_envelope(
        subject="reviewed",
        payload="original",
        created_by={"email": "signer@korenet.cloud"},
        signers=[{"email": "signer@korenet.cloud"}],
    )
    batch, form = _prepare_bulk(client, {"envelope-sign"})
    portal.STORE.void_envelope(
        envelope_id=env["id"], actor_email="signer@korenet.cloud", reason="Changed"
    )
    new = portal.STORE.create_envelope(
        subject="not reviewed",
        payload="new",
        created_by={"email": "creator@example.test"},
        signers=[{"email": "signer@korenet.cloud"}],
    )
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    assert portal.STORE.get(new["id"])["status"] == "sent"
    assert (
        portal.STORE.get_batch(batch["id"], "user-1")["results"][0]["status"]
        == "SKIPPED"
    )


def test_bulk_override_records_actor_not_other_peoples_signatures(client, monkeypatch):
    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.approval_policy, "operator", lambda user: "bryan@korenet.cloud"
    )
    env = portal.STORE.create_envelope(
        subject="owner review",
        payload="review me",
        created_by={"email": "creator@example.test"},
        signers=[{"email": "other@example.test"}],
    )
    assert b"owner review" in client.get("/?tab=inbox").data
    assert b"owner review" not in client.get("/?tab=pending").data
    batch, form = _prepare_bulk(client, {"envelope"})
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    updated = portal.STORE.get(env["id"])
    assert updated["status"] == "approved"
    assert updated["approval"]["actor"] == "bryan@korenet.cloud"
    assert updated["signers"] == env["signers"]


def test_bulk_rejects_tampering_and_other_actor(client):
    import app as portal

    _login(client)
    portal.STORE.create_envelope(
        subject="private",
        payload="record",
        created_by={"email": "creator@example.test"},
        signers=[{"email": "signer@korenet.cloud"}],
    )
    assert client.post("/bulk/review", data={"selection": "forged"}).status_code == 403
    batch, form = _prepare_bulk(client, {"envelope-sign"})
    with client.session_transaction() as state:
        state["user"] = {**state["user"], "sub": "other-user"}
    assert client.post(f"/bulk/{batch['id']}/confirm", data=form).status_code == 403
    assert portal.STORE.list_envelopes()[0]["status"] == "sent"


def test_bulk_partial_results_do_not_replay_successful_items(client, monkeypatch):
    import app as portal

    _login(client)
    for i in range(2):
        portal.STORE.create_envelope(
            subject=f"partial-{i}",
            payload=f"payload-{i}",
            created_by={"email": "creator@example.test"},
            signers=[{"email": "signer@korenet.cloud"}],
        )
    batch, form = _prepare_bulk(client, {"envelope-sign"})
    original = portal._apply_bulk_item
    calls = []

    def apply(user, item, reason, typed):
        calls.append(item["item"])
        if len(calls) == 2:
            raise TimeoutError("Offline fixture: ambiguous upstream outcome")
        return original(user, item, reason, typed)

    monkeypatch.setattr(portal, "_apply_bulk_item", apply)
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    result = portal.STORE.get_batch(batch["id"], "user-1")
    assert [row["status"] for row in result["results"]] == ["RECORDED", "UNCONFIRMED"]
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    assert len(calls) == 2


def test_bulk_workflow_vote_binds_review_revision_and_actor(client, monkeypatch):
    from types import SimpleNamespace

    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.escrow_signoff,
        "fetch_pending_approvals",
        lambda user: {
            "approvals": [
                {
                    "requestId": "assigned",
                    "canAct": True,
                    "revision": "reviewed-revision",
                    "amount": 100,
                    "currency": "USD",
                    "toAddress": "beneficiary-account",
                }
            ],
            "error": None,
        },
    )
    calls = []

    def upstream(method, path, user, body):
        calls.append((method, path, user["sub"], body))
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr(portal.escrow_signoff, "_request", upstream)
    batch, form = _prepare_bulk(client, {"workflow-vote"})
    client.post(f"/bulk/{batch['id']}/confirm", data=form)
    assert calls == [
        (
            "POST",
            "/api/Approval/vote",
            "user-1",
            {
                "requestId": "assigned",
                "decision": 0,
                "reason": form["reason"],
                "expectedRevision": "reviewed-revision",
            },
        )
    ]


def test_bulk_storage_claim_is_one_use_and_expiring(store, monkeypatch):
    batch = store.create_batch("actor", [{"item": "one"}])
    store.claim_batch(batch["id"], "actor")
    from signing_store import StoreError

    with pytest.raises(StoreError):
        store.claim_batch(batch["id"], "actor")
    newer = store.create_batch("actor", [{"item": "two"}])
    monkeypatch.setattr("signing_store.time.time", lambda: newer["createdAt"] + 601)
    with pytest.raises(StoreError):
        store.claim_batch(newer["id"], "actor")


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


# Queue remediation: source statuses, actor scope, owner role and history.
def test_signing_queue_tabs_and_owner_eligibility(client, monkeypatch):
    import app as portal

    _login(client, email="owner@korenet.cloud", name="Owner")

    def item(key, status, treasury=False, legal=False, **extra):
        return {
            "escrowId": key,
            "purpose": key,
            "finalStatus": status,
            "treasurySigned": treasury,
            "legalSigned": legal,
            "fullySigned": treasury and legal,
            **extra,
        }

    stale = item("terminal-row", "AWAITING_SIGNATURE")
    terminal = item("terminal-row", "SETTLED", True, True)
    ready = item("unsigned-row", "AWAITING_SIGNATURE")
    signed = item("signed-not-final", "PENDING_DISPATCH", True, True)
    mine = item(
        "other-leg-needed",
        "AWAITING_SIGNATURE",
        True,
        treasurySignerName="Owner <owner@korenet.cloud>",
    )
    queue = {
        "callerRole": "Owner_Signer",
        "callerSignerId": "owner@korenet.cloud",
        "callerIsOwner": True,
        "settlements": [stale, ready, signed, mine],
        "outbox": [terminal, item("outbox-stale", "PENDING_DISPATCH", True)],
    }
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: queue)
    inbox = client.get("/?tab=inbox").data
    assert b"unsigned-row" in inbox
    assert b"signed-not-final" not in inbox
    assert b"terminal-row" not in inbox
    assert b"other-leg-needed" not in inbox
    pending = client.get("/?tab=pending").data
    assert b"unsigned-row" not in pending
    assert b"signed-not-final" in pending and b"other-leg-needed" in pending
    assert b"terminal-row" not in pending and b"outbox-stale" not in pending
    complete = client.get("/?tab=complete").data
    assert b"terminal-row" in complete and b"signed-not-final" not in complete
    called = []

    def sign_off(*args):
        called.append(args)
        return {"ok": True, "error": None, "result": {}}

    monkeypatch.setattr(portal.escrow_signoff, "sign_off", sign_off)
    response = client.post("/escrow/terminal-row/sign", data={"leg": "Treasury_Signer"})
    assert response.status_code == 302 and not called
    assert b"Sign Treasury leg" not in client.get("/escrow/terminal-row").data
    assert b"Sign Treasury leg" in client.get("/escrow/unsigned-row").data
    assert b"Owner review enabled" in pending
    assert (
        client.post(
            "/escrow/unsigned-row/sign", data={"leg": "Treasury_Signer"}
        ).status_code
        == 302
    )
    assert called[0][1:] == ("unsigned-row", "Treasury_Signer")
    assert called[0][0]["email"] == "owner@korenet.cloud"


def test_possible_duplicate_warning_is_read_only_on_signing_surfaces(
    client, monkeypatch
):
    import app as portal

    _login(client, email="owner@korenet.cloud", name="Owner")
    row = {
        "escrowId": "synthetic-duplicate-review",
        "purpose": "Synthetic duplicate candidate",
        "finalStatus": "AWAITING_SIGNATURE",
        "treasurySigned": False,
        "legalSigned": False,
        "possibleDuplicate": True,
    }
    queue = {
        "callerRole": "Owner_Signer",
        "callerSignerId": "owner@korenet.cloud",
        "pending": [row],
    }
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: queue)

    def unexpected_sign(*args, **kwargs):
        pytest.fail("A read-only warning must not call the sign-off API")

    monkeypatch.setattr(portal.escrow_signoff, "sign_off", unexpected_sign)
    for path in ("/?tab=inbox", "/escrow/synthetic-duplicate-review", "/bulk"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"Possible duplicate escrow" in response.data
    bulk = client.get("/bulk").data
    assert b'data-duplicate="true"' in bulk
    assert b"Select all unflagged primary actions" in bulk
    assert row["treasurySigned"] is False


def test_complete_history_only_visible_to_parties(client):
    import app as portal

    _login(client, email="owner@korenet.cloud")
    for subject, creator in [
        ("private unrelated", "unrelated@korenet.cloud"),
        ("my old item", "owner@korenet.cloud"),
    ]:
        env = portal.STORE.create_envelope(
            subject=subject,
            payload="record",
            created_by={"email": creator, "name": creator},
            signers=[{"email": "other@korenet.cloud", "name": "Other"}],
        )
        portal.STORE.void_envelope(
            envelope_id=env["id"], actor_email=creator, reason="withdrawn"
        )
    history = client.get("/?tab=complete")
    assert history.status_code == 200
    assert b"my old item" in history.data and b"private unrelated" not in history.data
    assert b"my old item" not in client.get("/?tab=pending").data
    assert client.get("/api/envelopes?scope=complete").get_json()["count"] == 1


def test_queue_unavailable_does_not_claim_empty(client, monkeypatch):
    import app as portal

    _login(client)
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: None)
    monkeypatch.setattr(portal.escrow_signoff, "configured", lambda: True)
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Counts exclude unavailable escrow records" in resp.data


def test_unknown_signature_flags_and_terminal_rows_fail_closed():
    import escrow_signoff as escrow

    assert (
        escrow.eligible_legs(
            {"finalStatus": "SETTLED", "treasurySigned": False, "legalSigned": False},
            "Owner_Signer",
            "Owner",
        )
        == []
    )
    assert (
        escrow.eligible_legs({"finalStatus": "PENDING"}, "Owner_Signer", "Owner") == []
    )
    assert escrow.eligible_legs(
        {"treasurySigned": False, "legalSigned": False}, "Owner_Signer", "Owner"
    ) == ["Treasury_Signer", "Legal_Signer"]
    assert (
        escrow.eligible_legs(
            {
                "treasurySigned": False,
                "legalSigned": True,
                "legalSignerName": "Owner <owner@korenet.cloud>",
            },
            "Owner_Signer",
            "Owner",
            "owner@korenet.cloud",
        )
        == []
    )


def test_quorum_projection_requires_verified_votes(client, monkeypatch):
    import json

    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.quorum_sign, "EMAIL_TO_SIGNER", {"signer@korenet.cloud": "me"}
    )
    monkeypatch.setattr(
        portal.quorum_sign,
        "registry_read",
        lambda request_id: {
            "signatures": [{"signerId": "me", "signatureB64": "not-a-signature"}]
        },
    )
    request_doc = {
        "requestId": "q-test",
        "runbookId": "RB-TEST",
        "quorumPolicy": {"quorumSize": 1},
        "canonicalPayloadFields": ["requestId", "runbookId"],
        "authorizedSigners": [
            {
                "signerId": "me",
                "publicKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            }
        ],
    }
    env = portal.STORE.create_envelope(
        subject="Projected review",
        payload=json.dumps(
            {"kind": "QUORUM_REQUEST_PROJECTION", "request": request_doc}
        ),
        created_by={"email": "creator@korenet.cloud"},
        signers=[{"email": "signer@korenet.cloud"}],
        trusted_quorum_projection=True,
    )
    assert b"Projected review" in client.get("/?tab=inbox").data
    assert b"Projected review" not in client.get("/?tab=complete").data
    assert (
        client.post(
            f"/envelope/{env['id']}/sign",
            data={
                "typed_signature": "Not quorum",
                "payload_sha256": env["payloadSha256"],
            },
        ).status_code
        == 409
    )


def test_workflow_approval_card_remains_recipient_bound(client, monkeypatch):
    import app as portal

    _login(client)
    calls = []

    def pending(user):
        calls.append(user["email"])
        return [{"requestId": "assigned-approval", "paymentType": "Review"}]

    monkeypatch.setattr(portal.escrow_signoff, "fetch_pending_approvals", pending)
    monkeypatch.delenv("APPROVAL_WORKFLOW_URL", raising=False)
    inbox = client.get("/?tab=inbox").data
    assert b"assigned-approval" in inbox
    assert b"Inbox (1)" in inbox
    assert b"Workflow assignments" in inbox
    assert b"Check exact request in Admin Portal" in inbox
    assert (
        b"https://admin.korenet.cloud/approvals-console?requestId=assigned-approval"
        in inbox
    )
    assert b"controlcenter.korenet.cloud/approvals-inbox" not in inbox
    assert b"does not establish vote authority" in inbox
    pending_body = client.get("/?tab=pending").data
    assert b"assigned-approval" not in pending_body
    assert b"Pending (0)" in pending_body
    assert b"assigned-approval" not in client.get("/?tab=complete").data
    assert calls == ["signer@korenet.cloud"] * 3


def test_workflow_approval_read_failure_is_not_zero(client, monkeypatch):
    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.escrow_signoff, "fetch_pending_approvals", lambda user: None
    )
    body = client.get("/").data
    assert b"Per-user workflow approval queue unavailable" in body
    assert b"No workflow approvals returned" not in body


def test_untrusted_and_malformed_quorum_remain_pending_read_only(client):
    import json

    import app as portal

    _login(client)
    payload = json.dumps(
        {
            "kind": "QUORUM_REQUEST_PROJECTION",
            "request": {"authorizedSigners": "malformed"},
        }
    )
    creator = {"email": "signer@korenet.cloud"}
    for trusted, subject in [(False, "Untrusted legacy"), (True, "Malformed trusted")]:
        env = portal.STORE.create_envelope(
            subject=subject,
            payload=payload,
            created_by=creator,
            signers=[creator],
            trusted_quorum_projection=trusted,
        )
        detail = client.get(f"/envelope/{env['id']}")
        assert (
            detail.status_code == 200
            and b"Quorum source verification required" in detail.data
        )
        assert (
            client.post(f"/envelope/{env['id']}/void", data={"reason": "x"}).status_code
            == 409
        )
        assert (
            client.post(
                f"/envelope/{env['id']}/decline", data={"reason": "x"}
            ).status_code
            == 409
        )
        assert subject.encode() in client.get("/?tab=pending").data
        assert subject.encode() not in client.get("/?tab=complete").data
    assert (
        client.post(
            "/envelope/new",
            data={
                "subject": "Forgery",
                "payload": payload,
                "signers": "signer@korenet.cloud",
            },
        ).status_code
        == 400
    )


def test_verified_quorum_complete_cannot_be_voided_or_declined(client, monkeypatch):
    import base64
    import json

    import app as portal
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    _login(client)
    key = Ed25519PrivateKey.generate()
    doc = {
        "requestId": "trusted-q",
        "runbookId": "RB-TEST",
        "canonicalPayloadFields": ["requestId", "runbookId"],
        "quorumPolicy": {"quorumSize": 1},
        "authorizedSigners": [
            {
                "signerId": "me",
                "publicKey": base64.b64encode(
                    key.public_key().public_bytes_raw()
                ).decode(),
            }
        ],
    }
    doc["signatures"] = [
        {
            "signerId": "me",
            "signatureB64": base64.b64encode(
                key.sign(portal.quorum_sign.canonical_message(doc))
            ).decode(),
        }
    ]
    monkeypatch.setattr(
        portal.quorum_sign, "EMAIL_TO_SIGNER", {"signer@korenet.cloud": "me"}
    )
    monkeypatch.setattr(
        portal.quorum_sign, "registry_read", lambda request_id: {"signatures": []}
    )
    creator = {"email": "signer@korenet.cloud"}
    env = portal.STORE.create_envelope(
        subject="Verified Quorum",
        payload=json.dumps({"kind": "QUORUM_REQUEST_PROJECTION", "request": doc}),
        created_by=creator,
        signers=[creator],
        trusted_quorum_projection=True,
    )
    assert b"Verified Quorum" in client.get("/?tab=outbox").data
    assert b"Verified Quorum" not in client.get("/?tab=pending").data
    assert b"Void envelope" not in client.get(f"/envelope/{env['id']}").data
    assert (
        client.post(f"/envelope/{env['id']}/void", data={"reason": "x"}).status_code
        == 409
    )
    assert (
        client.post(f"/envelope/{env['id']}/decline", data={"reason": "x"}).status_code
        == 409
    )
    assert (
        portal.STORE.get(env["id"])["status"] == "sent"
    )  # projection only; no mutation of source.


def test_privileged_attestation_requires_exact_legacy_payload_and_parties(store):
    from signing_store import StoreError

    spec = {
        "subject": "Legacy quorum",
        "payload": "reviewed payload",
        "created_by": {"email": "creator@korenet.cloud"},
        "signers": [{"email": "signer@korenet.cloud"}],
    }
    env = store.create_envelope(**spec)
    with pytest.raises(StoreError):
        store.attest_trusted_quorum_projection(
            envelope_id=env["id"], reviewed_spec={**spec, "payload": "wrong payload"}
        )
    assert "trustedQuorumPayloadSha256" not in store.get(env["id"])
    result = store.attest_trusted_quorum_projection(
        envelope_id=env["id"], reviewed_spec=spec
    )
    assert result["trustedQuorumPayloadSha256"] == env["payloadSha256"]
    assert result["status"] == env["status"]
    assert result["signers"] == env["signers"]
    assert store.verify_audit_chain(env["id"])["ok"] is True


def test_approval_workflow_invalid_config_fails_closed(client, monkeypatch):
    import app as portal

    _login(client)
    monkeypatch.setenv("APPROVAL_WORKFLOW_URL", "https://approvals.korenet.cloud/")
    monkeypatch.setattr(
        portal.escrow_signoff, "fetch_pending_approvals", lambda user: []
    )
    body = client.get("/?tab=pending").data
    assert b"Approval workflow link unavailable" in body
    assert b'href="https://approvals.korenet.cloud/"' not in body


@pytest.mark.parametrize("unsupported", ["missing-fields", "RS256", "rsa-key"])
def test_projector_rejects_unsupported_request_before_publishing(tmp_path, unsupported):
    import json

    from project_quorum_request import STORE_SNIPPET, build_spec
    from quorum_request_validation import validate_projection_spec

    doc = {
        "requestId": "q-test",
        "runbookId": "RB-TEST",
        "canonicalPayloadFields": ["requestId", "runbookId"],
        "quorumPolicy": {
            "quorumSize": 1,
            "signatureScheme": "Ed25519-over-canonical-request",
        },
        "authorizedSigners": [
            {
                "signerId": "guy",
                "publicKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            }
        ],
    }
    path = tmp_path / "request.json"
    path.write_text(json.dumps(doc))
    spec = build_spec(path)
    validate_projection_spec(spec)
    if unsupported == "missing-fields":
        doc.pop("canonicalPayloadFields")
    elif unsupported == "RS256":
        doc["quorumPolicy"]["signatureScheme"] = "RS256"
    else:
        doc["authorizedSigners"][0]["publicKey"] = "QUJD"
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        build_spec(path)
    payload = json.loads(spec["payload"])
    payload["request"] = doc
    spec["payload"] = json.dumps(payload)
    with pytest.raises(ValueError):
        validate_projection_spec(spec)
    assert STORE_SNIPPET.index("validate_projection_spec(spec)") < STORE_SNIPPET.index(
        "store = EnvelopeStore()"
    )


def test_explicit_rs256_projection_is_pending_not_signable(client, monkeypatch):
    import json

    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.quorum_sign, "EMAIL_TO_SIGNER", {"signer@korenet.cloud": "me"}
    )
    doc = {
        "requestId": "rsa-test",
        "runbookId": "RB-TEST",
        "canonicalPayloadFields": ["requestId", "runbookId"],
        "quorumPolicy": {"quorumSize": 1, "signatureScheme": "RS256"},
        "authorizedSigners": [
            {
                "signerId": "me",
                "publicKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            }
        ],
    }
    env = portal.STORE.create_envelope(
        subject="Unsupported RSA",
        payload=json.dumps({"kind": "QUORUM_REQUEST_PROJECTION", "request": doc}),
        created_by={"email": "signer@korenet.cloud"},
        signers=[{"email": "signer@korenet.cloud"}],
        trusted_quorum_projection=True,
    )
    assert b"Unsupported RSA" not in client.get("/?tab=inbox").data
    assert b"Unsupported RSA" in client.get("/?tab=pending").data
    assert (
        b"Quorum source verification required"
        in client.get(f"/envelope/{env['id']}").data
    )


def test_workflow_discovery_rejects_malformed_request_identifiers(monkeypatch):
    from types import SimpleNamespace

    import escrow_signoff

    monkeypatch.setattr(escrow_signoff, "configured", lambda: True)
    for value in [17, None, "", " leading", "trailing ", "x" * 201]:
        monkeypatch.setattr(
            escrow_signoff,
            "_request",
            lambda *args: SimpleNamespace(
                status_code=200,
                json=lambda: {"success": True, "approvals": [{"requestId": value}]},
            ),
        )
        assert escrow_signoff.fetch_pending_approvals(
            {"email": "signer@korenet.cloud"}
        )["error"]
    monkeypatch.setattr(
        escrow_signoff,
        "_request",
        lambda *args: SimpleNamespace(
            status_code=200,
            json=lambda: {"success": True, "approvals": [{"requestId": "valid-id"}]},
        ),
    )
    assert escrow_signoff.fetch_pending_approvals(
        {"email": "signer@korenet.cloud"}
    ) == {"approvals": [{"requestId": "valid-id"}], "error": None}


def test_inbox_pending_outbox_disjoint(client, monkeypatch):
    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.escrow_signoff,
        "fetch_pending_approvals",
        lambda user: [
            {"requestId": "my-vote", "canAct": True},
            {"requestId": "other-vote", "canAct": False},
        ],
    )
    env = portal.STORE.create_envelope(
        subject="Sign me",
        payload="text",
        created_by={"email": "owner@korenet.cloud"},
        signers=[{"email": "signer@korenet.cloud"}],
    )
    inbox, pending = (client.get("/?tab=" + tab).data for tab in ["inbox", "pending"])
    assert b"Sign me" in inbox and b"my-vote" in inbox and b"other-vote" not in inbox
    assert (
        b"Sign me" not in pending
        and b"my-vote" not in pending
        and b"other-vote" in pending
    )
    client.post(
        f"/envelope/{env['id']}/sign",
        data={"typed_signature": "Kore Signer", "payload_sha256": env["payloadSha256"]},
    )
    assert b"Sign me" in client.get("/?tab=outbox").data
    assert client.get("/api/envelopes?scope=outbox").get_json()["count"] == 1
    assert b"Sign me" not in client.get("/?tab=pending").data


def test_approval_is_not_a_signature(client, monkeypatch):
    import re

    import app as portal

    _login(client)
    env = portal.STORE.create_envelope(
        subject="Pending elsewhere",
        payload="text",
        created_by={"email": "owner@korenet.cloud"},
        signers=[{"email": "other@korenet.cloud"}],
    )
    url = f"/envelope/{env['id']}"
    assert client.get(url).status_code == 403
    assert client.post("/pending/approve").status_code == 403
    monkeypatch.setattr(
        portal.approval_policy, "operator", lambda _: "guy@korenet.cloud"
    )
    assert client.post("/pending/approve", data={"token": "invalid"}).status_code == 403
    token = (
        re.search(rb'name="token" value="([^"]+)"', client.get(url).data)
        .group(1)
        .decode()
    )
    data = {"token": token, "reason": "Verified", "actor": "impersonator"}
    assert client.post("/pending/approve", data=data).status_code == 302
    assert client.post("/pending/approve", data=data).status_code == 409
    updated = portal.STORE.get(env["id"])
    assert updated["approval"]["actor"] == "guy@korenet.cloud"
    assert updated["status"] == "approved" and updated["signers"] == env["signers"]
    assert b"Pending elsewhere" not in client.get("/?tab=outbox").data


@pytest.mark.parametrize("approval_key", [None, "invalid-test-key"])
def test_pending_escrow_explains_missing_override_key_and_evidence(
    client, monkeypatch, approval_key
):
    import app as portal

    _login(client, email="owner@korenet.cloud", name="Owner")
    monkeypatch.setattr(portal.approval_policy, "operator", lambda user: user["email"])
    if approval_key is None:
        monkeypatch.delenv("SIGNING_APPROVAL_PRIVATE_KEY", raising=False)
    else:
        monkeypatch.setenv("SIGNING_APPROVAL_PRIVATE_KEY", approval_key)
    approval_only = {
        "escrowId": "approval-blocked",
        "purpose": "approval-blocked",
        "finalStatus": "AWAITING_SIGNATURE",
        "treasurySigned": True,
        "treasurySignerName": "Owner <owner@korenet.cloud>",
        "legalSigned": False,
        "canOverride": True,
        "revision": "review-1",
    }
    credit = {
        "escrowId": "credit-blocked",
        "purpose": "credit-blocked",
        "finalStatus": "RELEASED_PENDING_CREDIT",
        "treasurySigned": True,
        "legalSigned": True,
    }
    queue = {
        "callerRole": "Owner_Signer",
        "callerSignerId": "owner@korenet.cloud",
        "pending": [approval_only, credit],
    }
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: queue)

    def unexpected(*args, **kwargs):
        pytest.fail("Pending views must not approve or sign anything")

    monkeypatch.setattr(portal.escrow_signoff, "sign_off", unexpected)
    monkeypatch.setattr(portal.escrow_signoff, "approve_internal", unexpected)
    inbox = client.get("/?tab=inbox").data
    assert b"approval-blocked" not in inbox
    for path in ("/?tab=pending", "/escrow/approval-blocked"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"Why is this pending?" in response.data
        assert b"Outstanding sign-off: Legal." in response.data
        assert b"approved portal signing-key configuration missing" in response.data
        assert b"Approve override in my name" not in response.data
    assert (
        b"awaiting beneficiary credit evidence"
        in client.get("/escrow/credit-blocked").data
    )
    assert b"Sign Legal leg" not in client.get("/escrow/approval-blocked").data
    assert b"approval-blocked" not in client.get("/bulk").data


def test_bulk_selection_limit_has_visible_feedback_and_rejects_oversize(
    client, monkeypatch
):
    import re
    from html import unescape

    import app as portal

    _login(client)
    monkeypatch.setattr(
        portal.escrow_signoff,
        "fetch_pending_approvals",
        lambda user: [
            {"requestId": f"synthetic-{i}", "canAct": True, "revision": f"rev-{i}"}
            for i in range(portal.BULK_MAX_ITEMS + 1)
        ],
    )
    page = client.get("/bulk")
    assert page.status_code == 200
    assert f'data-limit="{portal.BULK_MAX_ITEMS}"' in page.text
    assert "Return to Pending" in page.text
    tokens = [
        unescape(token)
        for token in re.findall(r'name="selection" value="([^"]+)"', page.text)
    ]
    assert len(tokens) == portal.BULK_MAX_ITEMS + 1
    response = client.post("/bulk/review", data={"selection": tokens})
    assert response.status_code == 400
    assert b"distinct items per batch" in response.data
    assert not portal.STORE._read().get("batches")
    review = client.post("/bulk/review", data={"selection": tokens[:-1]})
    assert review.status_code == 200
    assert b"Confirm selected actions once" in review.data


@pytest.mark.parametrize(
    "role,already_signed",
    [
        ("Treasury_Signer", False),
        (None, True),
    ],
)
def test_escrow_signer_cannot_override_same_record(
    client, monkeypatch, role, already_signed
):
    import app as portal

    _login(client, email="owner@korenet.cloud", name="Owner")
    monkeypatch.setattr(portal.approval_policy, "operator", lambda user: user["email"])
    monkeypatch.setattr(
        portal.approval_policy, "portal_approval_key_ready", lambda: True
    )
    item = {
        "escrowId": "synthetic-separation",
        "purpose": "Synthetic separation fixture",
        "finalStatus": "INITIATED_AWAITING_BANK_CONFIRMATION",
        "treasurySigned": already_signed,
        "legalSigned": False,
        "signedByCaller": already_signed,
        "canOverride": True,
        "revision": "review-1",
    }
    queue = {
        "callerRole": role,
        "callerSignerId": "owner@korenet.cloud",
        "pending": [item],
    }
    monkeypatch.setattr(portal.escrow_signoff, "fetch_queue", lambda user: queue)

    def unexpected(*args, **kwargs):
        pytest.fail(
            "A current or previous sign-off actor must not generate an override"
        )

    monkeypatch.setattr(portal.approval_policy, "portal_proof", unexpected)
    monkeypatch.setattr(portal.escrow_signoff, "approve_internal", unexpected)
    detail = client.get("/escrow/synthetic-separation")
    assert detail.status_code == 200
    assert b"Approve override in my name" not in detail.data

    with client.session_transaction() as state:
        user = state["user"]
    with portal.app.test_request_context():
        catalog, _ = portal._bulk_catalog(user)
    assert "escrow:synthetic-separation" not in catalog
    assert ("escrow-sign:synthetic-separation" in catalog) is (not already_signed)

    # Simulate a form token issued before the caller became ineligible.
    token = portal._forms().dumps(
        [user["sub"], "escrow", "synthetic-separation", "review-1"]
    )
    response = client.post("/pending/approve", data={"token": token, "reason": "test"})
    assert response.status_code == 403


def test_independent_escrow_reviewer_still_has_override_option():
    import escrow_signoff

    item = {
        "canOverride": True,
        "signedByCaller": False,
        "finalStatus": "INITIATED_AWAITING_BANK_CONFIRMATION",
    }
    assert escrow_signoff.escrow_override_eligible(item, [])
    assert not escrow_signoff.escrow_override_eligible(item, ["Legal_Signer"])
    assert not escrow_signoff.escrow_override_eligible(
        {**item, "finalStatus": "SETTLED"}, []
    )
