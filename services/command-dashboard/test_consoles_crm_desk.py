"""Tests for the CRM desk console and its read-only crm-portal proxy."""

from __future__ import annotations

import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import crm_desk  # noqa: E402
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

    def request(self, method, url, headers=None, timeout=None, **kw):
        self.calls.append({"method": method, "url": url, "headers": headers, **kw})
        if self.exc:
            raise self.exc
        return self.resp


def _app(http, base="http://crm:8080", key="svc", lick="lk"):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    crm_desk.register(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        base_url=base,
        api_key=key,
        lick_key=lick,
        http=http,
    )
    return app


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ops@kore", "name": "Ops", "roles": ["operator"]}


def test_nav_and_page_render_write_catalog():
    assert crm_desk.NAV == [("Business", "CRM Desk", "/crm-desk")]
    html = _app(_Http()).test_client().get("/crm-desk").get_data(as_text=True)
    assert "<h1>CRM Desk</h1>" in html
    assert "__WRITE_ACTIONS__" not in html
    assert '"crm.ticket.comment"' in html
    assert "/api/workflow-fabric/runs" in html
    assert "Idempotency-Key" in html


def test_write_catalog_is_non_financial():
    banned = ("payroll", "payment", "beneficiar", "account", "ledger", "vault")
    for action in crm_desk.WRITE_ACTIONS:
        text = (action["key"] + action["crmEndpoint"]).lower()
        assert not any(b in text for b in banned), action


def test_proxy_requires_session():
    http = _Http()
    r = _app(http).test_client().get("/api/crm-desk/contacts")
    assert r.status_code == 401
    assert http.calls == []


def test_activation_required_names_missing_env():
    c = _app(_Http(), base="", key="", lick="").test_client()
    _login(c)
    r = c.get("/api/crm-desk/contacts")
    assert r.status_code == 503
    body = r.get_json()
    assert body["error"] == "activation_required"
    assert body["missing"] == [
        "CRM_BASE_URL",
        "CRM_API_KEY",
        "CRM_LICK_KEY (or UNIVERSAL_LICK_HMAC_KEY)",
    ]


def test_proxy_rejects_unlisted_paths_and_writes():
    http = _Http()
    c = _app(http).test_client()
    _login(c)
    for sub in ("payroll", "payments", "beneficiaries", "contacts/../payroll"):
        assert c.get(f"/api/crm-desk/{sub}").status_code == 404
    assert c.post("/api/crm-desk/contacts", json={"name": "x"}).status_code == 405
    assert c.patch("/api/crm-desk/contacts/abc", json={}).status_code == 405
    assert http.calls == []


def test_proxy_signs_and_filters_query():
    http = _Http(_Resp(200, json.dumps({"data": [], "total": 0}).encode()))
    c = _app(http).test_client()
    _login(c)
    r = c.get(
        "/api/crm-desk/cases?status=OPEN&desk=OPS&evil=1&q=abc",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    assert call["method"] == "GET"
    assert call["allow_redirects"] is False
    assert call["url"] == "http://crm:8080/api/cases?desk=OPS&q=abc&status=OPEN"
    h = call["headers"]
    assert h["X-KoreNet-Service-Key"] == "svc"
    assert h["X-Correlation-Id"] == "corr-12345678"
    expected = wf.sign(
        "lk",
        "GET",
        "/api/cases?desk=OPS&q=abc&status=OPEN",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected


def test_proxy_generates_correlation_when_invalid():
    http = _Http(_Resp(200, b'{"data": []}'))
    c = _app(http).test_client()
    _login(c)
    r = c.get("/api/crm-desk/contacts", headers={"X-Correlation-Id": "bad id"})
    corr = r.headers["X-Correlation-Id"]
    assert corr != "bad id" and len(corr) == 36
    assert http.calls[0]["headers"]["X-Correlation-Id"] == corr


def test_accounts_are_masked():
    rows = [
        {
            "account_number": "62000012345",
            "iban": "GB29NWBK60161331926819",
            "routing_number": "250655",
            "currency": "ZAR",
        }
    ]
    body = json.dumps({"data": rows, "accounts": rows, "total": 1}).encode()
    c = _app(_Http(_Resp(200, body))).test_client()
    _login(c)
    out = c.get("/api/crm-desk/accounts").get_json()
    for key in ("data", "accounts"):
        row = out[key][0]
        assert row["account_number"] == "\u2022\u2022\u2022\u20222345"
        assert row["iban"] == "\u2022\u2022\u2022\u20226819"
        assert row["routing_number"] == "\u2022\u2022\u2022\u20220655"
        assert row["currency"] == "ZAR"
    assert "62000012345" not in json.dumps(out)


def test_unreachable_upstream_is_502():
    c = _app(_Http(exc=requests.ConnectionError("down"))).test_client()
    _login(c)
    r = c.get("/api/crm-desk/contacts")
    assert r.status_code == 502
    assert r.get_json()["error"] == "crm_unreachable"


def test_non_json_or_redirect_upstream_is_502():
    for resp in (
        _Resp(200, b"<html>login</html>"),
        _Resp(302, b'{"x":1}', {"Location": "/auth/login"}),
    ):
        c = _app(_Http(resp)).test_client()
        _login(c)
        r = c.get("/api/crm-desk/pipelines/deals")
        assert r.status_code == 502
        assert r.get_json()["error"] == "crm_invalid_response"


def test_upstream_error_status_passes_through():
    c = _app(_Http(_Resp(404, b'{"error": "Case not found"}'))).test_client()
    _login(c)
    r = c.get("/api/crm-desk/cases/CASE-0001")
    assert r.status_code == 404
    assert r.get_json()["error"] == "Case not found"


def test_status_reports_dependencies_without_secrets():
    http = _Http(_Resp(200, b'{"status":"healthy"}'))
    c = _app(http, key="super-secret").test_client()
    _login(c)
    r = c.get("/api/crm-desk/status")
    assert r.status_code == 200
    body = r.get_json()
    assert body["dependencies"]["CRM_API_KEY"] == "configured"
    assert body["dependencies"]["crm-portal /health"] == "ready"
    assert body["missing"] == []
    assert "super-secret" not in r.get_data(as_text=True)
    assert http.calls[0]["url"] == "http://crm:8080/health"


def test_status_unconfigured_and_unauthenticated():
    c = _app(_Http(), base="", key="", lick="").test_client()
    assert c.get("/api/crm-desk/status").status_code == 401
    _login(c)
    body = c.get("/api/crm-desk/status").get_json()
    assert body["dependencies"]["CRM_BASE_URL"] == "missing"
    assert "crm-portal /health" not in body["dependencies"]


def test_env_configuration(monkeypatch):
    monkeypatch.setenv("CRM_BASE_URL", "http://crm-env:8080/")
    monkeypatch.setenv("CRM_API_KEY", "k")
    monkeypatch.delenv("CRM_LICK_KEY", raising=False)
    monkeypatch.setenv("UNIVERSAL_LICK_HMAC_KEY", "u")
    http = _Http(_Resp(200, b"{}"))
    app = Flask(__name__)
    app.secret_key = "t"
    crm_desk.register(app, page=lambda t, a, b: b, http=http)
    c = app.test_client()
    _login(c)
    assert c.get("/api/crm-desk/desks/summary").status_code == 200
    assert http.calls[0]["url"] == "http://crm-env:8080/api/desks/summary"
