"""Tests for the workflow designer console and its signed designer proxy."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import requests  # noqa: E402
import workflow_fabric as wf  # noqa: E402
from consoles import workflow_designer as wd  # noqa: E402
from flask import Flask  # noqa: E402

GUID = "3f2c8a1e-5b7d-4e9a-8c1f-0a2b3c4d5e6f"


class _Resp:
    def __init__(self, status=200, body=b"{}"):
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


def _app(http, base="http://fabric:8080", key="k"):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    wd.register(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        base_url=base,
        hmac_key=key,
        http=http,
    )
    return app


def _login(client, roles=("workflow.operator",)):
    with client.session_transaction() as s:
        s["user"] = {"email": "alice@kore", "name": "Alice", "roles": list(roles)}


def test_nav_entry_and_page_render():
    assert wd.NAV == [("Operations", "Workflow Designer", "/workflow-designer")]
    html = _app(_Http()).test_client().get("/workflow-designer").get_data(as_text=True)
    assert "<h1>Workflow Designer</h1>" in html
    assert "/api/workflow-designer/" in html
    # Publishing is a governed run through the existing fabric proxy, with an idempotency key.
    assert "/api/workflow-fabric/" in html
    assert "'runs'" in html and "workflow.definition.publish" in html
    assert "Idempotency-Key" in html
    assert "Publish disabled:" in html


def test_proxy_requires_session():
    http = _Http()
    resp = _app(http).test_client().get("/api/workflow-designer/templates")
    assert resp.status_code == 401
    assert http.calls == []


@pytest.mark.parametrize(
    "base,key,missing",
    [
        ("", "k", ["WORKFLOW_FABRIC_URL"]),
        ("http://fabric", "", ["WORKFLOW_FABRIC_LICK_KEY"]),
        ("", "", ["WORKFLOW_FABRIC_URL", "WORKFLOW_FABRIC_LICK_KEY"]),
    ],
)
def test_activation_required_names_missing_settings(base, key, missing):
    http = _Http()
    client = _app(http, base=base, key=key).test_client()
    _login(client)
    resp = client.get("/api/workflow-designer/templates")
    assert resp.status_code == 503
    body = resp.get_json()
    assert body["error"] == "activation_required"
    assert body["missing"] == missing
    for name in missing:
        assert name in body["detail"]
    assert http.calls == []


@pytest.mark.parametrize(
    "method,sub,status",
    [
        ("GET", "runs", 404),
        ("GET", "../runs", 404),
        ("GET", "definitions/not-a-guid", 404),
        ("POST", f"definitions/{GUID}/publish", 404),
        ("POST", "templates", 405),
        ("GET", "validate", 405),
        ("GET", f"definitions/{GUID}/versions", 405),
    ],
)
def test_proxy_allow_list(method, sub, status):
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    resp = client.open(f"/api/workflow-designer/{sub}", method=method, data=b"{}")
    assert resp.status_code == status
    assert http.calls == []


def test_get_is_signed_and_correlated():
    http = _Http(_Resp(200, b'{"templates":[]}'))
    client = _app(http).test_client()
    _login(client)
    resp = client.get(
        "/api/workflow-designer/templates",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert resp.status_code == 200
    assert resp.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    assert call["url"] == "http://fabric:8080/api/v1/workflow/designer/templates"
    h = call["headers"]
    assert h["X-Correlation-Id"] == "corr-12345678"
    assert h["X-Kore-LICK-Signature"] == wf.sign(
        "k",
        "GET",
        "/api/v1/workflow/designer/templates",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    claims = json.loads(base64.urlsafe_b64decode(h["X-Kore-Actor"] + "=="))
    assert claims["sub"] == "alice@kore"
    assert claims["roles"] == ["workflow.operator"]


def test_post_body_is_signed_and_query_is_dropped():
    http = _Http(_Resp(201, b'{"id":"x","version":2}'))
    client = _app(http).test_client()
    _login(client)
    body = json.dumps({"expectedLatestVersion": 1, "definition": {"steps": []}})
    resp = client.post(
        f"/api/workflow-designer/definitions/{GUID}/versions?x=1",
        data=body,
        headers={"X-Correlation-Id": "bad"},
    )
    assert resp.status_code == 201
    call = http.calls[0]
    path = f"/api/v1/workflow/designer/definitions/{GUID}/versions"
    assert call["url"] == "http://fabric:8080" + path
    assert call["data"] == body.encode()
    h = call["headers"]
    assert h["Content-Type"] == "application/json"
    assert h["X-Correlation-Id"] != "bad" and len(h["X-Correlation-Id"]) == 36
    canonical = "\n".join(
        [
            "POST",
            path,
            h["X-Kore-LICK-Timestamp"],
            h["X-Kore-LICK-Nonce"],
            hashlib.sha256(body.encode()).hexdigest(),
            h["X-Kore-Actor"],
        ]
    )
    import hmac

    assert (
        h["X-Kore-LICK-Signature"]
        == hmac.new(b"k", canonical.encode(), hashlib.sha256).hexdigest()
    )


def test_upstream_errors_pass_through():
    http = _Http(_Resp(400, b'{"error":"invalid_definition"}'))
    client = _app(http).test_client()
    _login(client)
    resp = client.post("/api/workflow-designer/validate", data=b'{"definition":{}}')
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "invalid_definition"


def test_unreachable_upstream_returns_502():
    http = _Http(exc=requests.ConnectionError("down"))
    client = _app(http).test_client()
    _login(client)
    resp = client.get(
        "/api/workflow-designer/definitions",
        headers={"X-Correlation-Id": "corr-abcdefgh"},
    )
    assert resp.status_code == 502
    assert resp.get_json() == {
        "error": "fabric_unreachable",
        "correlationId": "corr-abcdefgh",
    }


def test_session_without_subject_is_rejected():
    http = _Http()
    client = _app(http).test_client()
    with client.session_transaction() as s:
        s["user"] = {"name": "anon", "roles": []}
    assert client.get("/api/workflow-designer/templates").status_code == 401
    assert http.calls == []


def test_registered_by_console_package(monkeypatch):
    monkeypatch.delenv("WORKFLOW_FABRIC_URL", raising=False)
    import consoles

    app = Flask(__name__)
    app.secret_key = "t"
    monkeypatch.setattr(consoles, "_nav", [])
    loaded = consoles.register_all(app, lambda t, a, b: t)
    assert "workflow_designer" in loaded
    assert ("Operations", "Workflow Designer", "/workflow-designer") in (
        consoles.nav_entries()
    )
    client = app.test_client()
    with client.session_transaction() as s:
        s["user"] = {"email": "a@k", "roles": []}
    resp = client.get("/api/workflow-designer/templates")
    assert resp.status_code == 503
    assert "WORKFLOW_FABRIC_URL" in resp.get_json()["missing"]
