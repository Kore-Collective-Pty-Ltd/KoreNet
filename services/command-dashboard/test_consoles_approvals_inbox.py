"""Tests for the unified approvals and signing inbox console."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys

import jwt as pyjwt
import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import approvals_inbox as inbox  # noqa: E402
from flask import Flask  # noqa: E402

IDEM = "i" * 12
APPROVAL_ID = "0192f0c4-7d1e-7a00-8b1c-3f2a9e5d4c10"
ENV = {
    "KOREAPPROVALS_URL": "http://korenet-approvals:8080/",
    "KOREAPPROVALS_JWT_SECRET": "jwt-secret-for-tests",
    "KOREAPPROVALS_LICK_KEY": "lick",
}


class _Resp:
    def __init__(self, status=200, body=b"[]"):
        self.status_code = status
        self.content = body
        self.headers = {}


class _Http:
    def __init__(self, resp=None, exc=None):
        self.calls = []
        self.resp = resp or _Resp()
        self.exc = exc

    def request(self, method, url, data=None, headers=None, timeout=None):
        self.calls.append(
            {"method": method, "url": url, "data": data, "headers": headers}
        )
        if self.exc:
            raise self.exc
        return self.resp


def _client(http=None, env=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    inbox.register(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        env=ENV if env is None else env,
        http=http or _Http(),
    )
    return app.test_client()


def _login(client, email="carol@kore", roles=("workflow.approver",)):
    with client.session_transaction() as s:
        s["user"] = {"email": email, "name": "Carol", "roles": list(roles)}


def test_nav_entry_and_page_reference_both_sources():
    assert inbox.NAV == [("Orchestration", "Approvals Inbox", "/approvals-inbox")]
    html = _client().get("/approvals-inbox").get_data(as_text=True)
    assert "Approvals Inbox" in html
    assert "/api/workflow-fabric/gates" in html
    assert "/api/approvals-inbox/koreapprovals/pending" in html
    assert "kwf-signer" in html


def test_me_requires_session_and_reports_decider_role():
    client = _client()
    assert client.get("/api/approvals-inbox/me").status_code == 401
    _login(client, roles=("m365_user",))
    assert client.get("/api/approvals-inbox/me").get_json() == {
        "subject": "carol@kore",
        "canDecideKoreApprovals": False,
        "deciderRole": "workflow.approver",
    }


def test_proxy_requires_session():
    http = _Http()
    r = _client(http).get("/api/approvals-inbox/koreapprovals/pending")
    assert r.status_code == 401
    assert http.calls == []


def test_activation_required_names_each_missing_variable():
    http = _Http()
    client = _client(http, env={"KOREAPPROVALS_URL": "http://korenet-approvals:8080"})
    _login(client)
    r = client.get("/api/approvals-inbox/koreapprovals/pending")
    assert r.status_code == 503
    body = r.get_json()
    assert body["error"] == "activation_required"
    assert body["missing"] == ["KOREAPPROVALS_JWT_SECRET", "KOREAPPROVALS_LICK_KEY"]
    assert "KOREAPPROVALS_JWT_SECRET" in body["detail"]
    assert http.calls == []


def test_rejects_paths_outside_allow_list():
    http = _Http()
    client = _client(http)
    _login(client)
    for sub in ("queue", "../admin", f"{APPROVAL_ID}/cancel", "for-payment"):
        assert (
            client.get(f"/api/approvals-inbox/koreapprovals/{sub}").status_code == 404
        )
    for sub in ("pending", f"queue/{APPROVAL_ID}", f"{APPROVAL_ID}/escalate", ""):
        r = client.post(f"/api/approvals-inbox/koreapprovals/{sub}", json={})
        assert r.status_code == 404
    assert (
        client.get(
            f"/api/approvals-inbox/koreapprovals/{APPROVAL_ID}/approve"
        ).status_code
        == 404
    )
    assert http.calls == []


def test_pending_read_is_signed_with_operator_jwt_and_correlation():
    http = _Http(_Resp(200, b'[{"id":"x"}]'))
    client = _client(http)
    _login(client)
    r = client.get(
        "/api/approvals-inbox/koreapprovals/pending?limit=9999",
        headers={"X-Correlation-Id": "corr-abcdef12"},
    )
    assert r.status_code == 200
    assert r.get_json() == [{"id": "x"}]
    assert r.headers["X-Correlation-Id"] == "corr-abcdef12"
    call = http.calls[0]
    path = "/api/v1/approvals/queue?status=Pending&limit=200"
    assert call["method"] == "GET"
    assert call["url"] == "http://korenet-approvals:8080" + path
    h = call["headers"]
    assert h["X-Correlation-Id"] == "corr-abcdef12"
    token = h["Authorization"].removeprefix("Bearer ")
    claims = pyjwt.decode(
        token,
        ENV["KOREAPPROVALS_JWT_SECRET"],
        algorithms=["HS256"],
        audience="api.korenet.cloud",
        issuer="korenet.cloud",
    )
    for claim in ("sub", "unique_name", "preferred_username", "email"):
        assert claims[claim] == "carol@kore"
    assert "roles" not in claims and "name" not in claims
    assert claims["exp"] - claims["iat"] == 120
    assert h["X-Kore-LICK-Signature"] == wf.sign(
        "lick",
        "GET",
        path,
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-Actor"] == wf.actor_assertion(
        {"email": "carol@kore", "name": "Carol", "roles": ["workflow.approver"]}
    )


def test_invalid_correlation_is_replaced():
    http = _Http()
    client = _client(http)
    _login(client)
    r = client.get(
        "/api/approvals-inbox/koreapprovals/pending",
        headers={"X-Correlation-Id": "bad id!"},
    )
    assert r.headers["X-Correlation-Id"] != "bad id!"
    assert http.calls[0]["headers"]["X-Correlation-Id"] == r.headers["X-Correlation-Id"]


def test_item_read_lowercases_guid():
    http = _Http(_Resp(200, b"{}"))
    client = _client(http)
    _login(client)
    client.get(f"/api/approvals-inbox/koreapprovals/queue/{APPROVAL_ID.upper()}")
    assert http.calls[0]["url"].endswith(f"/api/v1/approvals/queue/{APPROVAL_ID}")


def test_decision_requires_approver_role():
    http = _Http()
    client = _client(http)
    _login(client, roles=("admin", "superadmin"))
    r = client.post(
        f"/api/approvals-inbox/koreapprovals/{APPROVAL_ID}/approve", json={}
    )
    assert r.status_code == 403
    assert r.get_json()["required_roles"] == ["workflow.approver"]
    assert http.calls == []


def test_decision_forwards_only_reason_so_host_four_eyes_uses_jwt_actor():
    http = _Http(_Resp(200, b'{"status":"Approved"}'))
    client = _client(http)
    _login(client)
    r = client.post(
        f"/api/approvals-inbox/koreapprovals/{APPROVAL_ID}/approve",
        json={"reason": "checked", "actorName": "someone-else@kore"},
        headers={"Idempotency-Key": IDEM},
    )
    assert r.status_code == 200
    call = http.calls[0]
    path = f"/api/v1/approvals/{APPROVAL_ID}/approve"
    assert call["method"] == "POST"
    assert call["url"] == "http://korenet-approvals:8080" + path
    assert json.loads(call["data"]) == {"reason": "checked"}
    h = call["headers"]
    assert h["Idempotency-Key"] == IDEM
    assert h["Content-Type"] == "application/json"
    assert h["X-Kore-LICK-Signature"] == wf.sign(
        "lick",
        "POST",
        path,
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        call["data"],
        h["X-Kore-Actor"],
    )


def test_reject_rejects_non_string_reason():
    http = _Http()
    client = _client(http)
    _login(client)
    for bad in (123, "x" * 1001):
        r = client.post(
            f"/api/approvals-inbox/koreapprovals/{APPROVAL_ID}/reject",
            json={"reason": bad},
        )
        assert r.status_code == 400
    assert http.calls == []


def test_upstream_errors_pass_status_and_wrap_non_json():
    client = _client(_Http(_Resp(500, b"")))
    _login(client)
    r = client.post(
        f"/api/approvals-inbox/koreapprovals/{APPROVAL_ID}/approve", json={}
    )
    assert r.status_code == 500
    assert r.get_json() == {"error": "koreapprovals_error", "status": 500}
    client = _client(_Http(_Resp(401, b"<html>nope</html>")))
    _login(client)
    r = client.get("/api/approvals-inbox/koreapprovals/pending")
    assert r.status_code == 401
    assert r.get_json()["error"] == "koreapprovals_error"


def test_unreachable_upstream_returns_502():
    client = _client(_Http(exc=requests.ConnectionError("down")))
    _login(client)
    r = client.get(
        "/api/approvals-inbox/koreapprovals/pending",
        headers={"X-Correlation-Id": "corr-abcdef12"},
    )
    assert r.status_code == 502
    assert r.get_json() == {
        "error": "koreapprovals_unreachable",
        "correlationId": "corr-abcdef12",
    }


def test_operator_token_matches_dotnet_key_conventions():
    raw = b"\x00\x01binary-key"
    secret = "base64:" + base64.b64encode(raw).decode()
    token = inbox.operator_token(secret, "dan@kore", "iss", "aud", now=1700000000)
    header = pyjwt.get_unverified_header(token)
    expected_kid = (
        base64.b64encode(hashlib.sha256(raw).digest()[:8])
        .decode()
        .replace("+", "-")
        .replace("/", "_")
        .rstrip("=")
    )
    assert header["kid"] == expected_kid
    claims = pyjwt.decode(
        token,
        raw,
        algorithms=["HS256"],
        audience="aud",
        issuer="iss",
        options={"verify_exp": False, "verify_nbf": False, "verify_iat": False},
    )
    assert claims["sub"] == "dan@kore"
    assert claims["exp"] == 1700000120


def test_registered_through_console_package(monkeypatch):
    import consoles

    monkeypatch.setattr(consoles, "_nav", [])
    app = Flask(__name__)
    app.secret_key = "test"
    loaded = consoles.register_all(app, lambda t, a, b: t)
    assert "approvals_inbox" in loaded
    assert (
        "Orchestration",
        "Approvals Inbox",
        "/approvals-inbox",
    ) in consoles.nav_entries()
