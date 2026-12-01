"""Tests for the Workflow Fabric console page and signed proxy."""

from __future__ import annotations

import base64
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from flask import Flask  # noqa: E402


class _Resp:
    def __init__(self, status=200, body=b"{}", headers=None):
        self.status_code = status
        self.content = body
        self.headers = headers or {}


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


def _app(http, base="http://fabric:8080", key="k"):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    wf.register_workflow_fabric(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        base_url=base,
        hmac_key=key,
        http=http,
    )
    return app


def _login(client, roles=("approver",)):
    with client.session_transaction() as s:
        s["user"] = {"email": "bob@kore", "name": "Bob", "roles": list(roles)}


def test_signature_matches_dotnet_vector():
    # Same vector is asserted in KoreWorkflow.Fabric.Module.Tests/UnitTests.cs.
    sig = wf.sign(
        "k",
        "post",
        "/api/v1/workflow/runs",
        "1700000000",
        "n0nce",
        b'{"a":1}',
        "YWN0b3I",
    )
    assert sig == "637b6aff52b076f564abb36f4e0fe529bff27f843f0312649aefcdde67248858"


def test_page_renders_console():
    client = _app(_Http()).test_client()
    html = client.get("/workflow-fabric").get_data(as_text=True)
    assert "Workflow Fabric" in html
    assert "/api/workflow-fabric/" in html


def test_proxy_requires_session():
    http = _Http()
    r = _app(http).test_client().get("/api/workflow-fabric/summary")
    assert r.status_code == 401
    assert http.calls == []


def test_proxy_reports_activation_required_when_unconfigured():
    client = _app(_Http(), base="", key="").test_client()
    _login(client)
    r = client.get("/api/workflow-fabric/summary")
    assert r.status_code == 503
    assert r.get_json()["error"] == "activation_required"


def test_proxy_rejects_paths_outside_allow_list():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    for sub in ("../../admin", "runs/123/delete", "actions/x/execute"):
        assert client.get(f"/api/workflow-fabric/{sub}").status_code == 404
    assert http.calls == []


def test_proxy_signs_and_forwards_identity_correlation_and_idempotency():
    http = _Http(_Resp(201, b'{"id":"r1"}', {"Idempotent-Replayed": "false"}))
    client = _app(http).test_client()
    _login(client, roles=("ops", "approver"))
    body = json.dumps({"actionKey": "ops.notice.publish"}).encode()
    r = client.post(
        "/api/workflow-fabric/runs",
        data=body,
        content_type="application/json",
        headers={"X-Correlation-Id": "corr-12345678", "Idempotency-Key": "idem-1"},
    )
    assert r.status_code == 201
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    h = call["headers"]
    assert call["url"] == "http://fabric:8080/api/v1/workflow/runs"
    assert h["Idempotency-Key"] == "idem-1"
    assert h["X-Correlation-Id"] == "corr-12345678"
    actor = json.loads(
        base64.urlsafe_b64decode(
            h["X-Kore-Actor"] + "=" * (-len(h["X-Kore-Actor"]) % 4)
        )
    )
    assert actor == {
        "sub": "bob@kore",
        "name": "Bob",
        "email": "bob@kore",
        "tenant": "platform",
        "roles": ["ops", "approver"],
    }
    expected = wf.sign(
        "k",
        "POST",
        "/api/v1/workflow/runs",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        body,
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected


def test_proxy_replaces_malformed_correlation_id():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    r = client.get(
        "/api/workflow-fabric/runs?status=Open", headers={"X-Correlation-Id": "bad id!"}
    )
    sent = http.calls[0]["headers"]["X-Correlation-Id"]
    assert sent != "bad id!" and len(sent) == 36
    assert http.calls[0]["url"].endswith("/api/v1/workflow/runs?status=Open")
    assert r.headers["X-Correlation-Id"] == sent


def test_proxy_maps_readyz_to_service_probe():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    client.get("/api/workflow-fabric/readyz")
    assert http.calls[0]["url"].endswith("/readyz")
    assert "/api/v1/workflow/" not in http.calls[0]["url"]


def test_proxy_fails_closed_when_fabric_unreachable():
    import requests

    client = _app(_Http(exc=requests.ConnectionError("down"))).test_client()
    _login(client)
    r = client.get("/api/workflow-fabric/summary")
    assert r.status_code == 502
    assert r.get_json()["error"] == "fabric_unreachable"


def test_app_registers_workflow_fabric_route(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    import app as dashboard

    rules = {r.rule for r in dashboard.app.url_map.iter_rules()}
    assert "/workflow-fabric" in rules
    assert "/api/workflow-fabric/<path:sub>" in rules
