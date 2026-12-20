"""Tests for the read-only Omega Command desk console."""

from __future__ import annotations

import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))

from consoles import omega_command_desk as desk  # noqa: E402
from flask import Flask  # noqa: E402

ENV = {
    "OMEGA_COMMAND_DESK_LICK_KEY": "k",
    "OMEGA_PORTAL_URL": "http://upstream:8080/",
}


class _Resp:
    def __init__(
        self, status=200, body=b'{"status":"ok"}', content_type="application/json"
    ):
        self.status_code = status
        self.content = body
        self.headers = {"Content-Type": content_type}


class _Http:
    def __init__(self, resp=None, exc=None):
        self.calls = []
        self.resp = resp or _Resp()
        self.exc = exc

    def request(self, method, url, headers=None, timeout=None, data=None):
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "data": data}
        )
        if self.exc:
            raise self.exc
        return self.resp


def _client(http, env=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    desk.register(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        env=ENV if env is None else env,
        http=http,
    )
    return app.test_client()


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ann@kore", "name": "Ann", "roles": ["ops"]}


def test_nav_and_page_have_no_state_changing_calls():
    assert desk.NAV == [("Command", "Omega Command", "/omega-command")]
    html = _client(_Http()).get("/omega-command").get_data(as_text=True)
    assert "/api/omega-command/" in html
    assert "credentials:'same-origin'" in desk._BODY


def test_requires_session():
    c = _client(_Http())
    assert c.get("/api/omega-command/sources").status_code == 401
    assert c.get("/api/omega-command/omega-portal/omega/catalogue").status_code == 401


def test_sources_report_activation_dependencies():
    c = _client(_Http(), env={})
    _login(c)
    body = c.get("/api/omega-command/sources").get_json()
    assert body["omega-portal"]["state"] == "activation_required"
    assert set(body["omega-portal"]["missing"]) == {
        "OMEGA_PORTAL_URL",
        "OMEGA_COMMAND_DESK_LICK_KEY",
    }
    r = c.get("/api/omega-command/omega-portal/omega/endstate")
    assert r.status_code == 503 and r.get_json()["error"] == "activation_required"


def test_rejects_unlisted_paths_queries_and_methods():
    http = _Http()
    c = _client(http)
    _login(c)
    assert c.get("/api/omega-command/omega-portal/omega/execute").status_code == 404
    assert c.get("/api/omega-command/nope/omega/catalogue").status_code == 404
    assert (
        c.get("/api/omega-command/omega-portal/omega/catalogue?x=1").status_code == 400
    )
    assert c.post("/api/omega-command/omega-portal/omega/catalogue").status_code == 404
    assert http.calls == []


def test_post_writes_are_allowlisted_signed_and_forwarded():
    http = _Http(_Resp(status=200, body=b'{"refreshed":77}'))
    c = _client(http)
    _login(c)
    # allowed write path forwards method + JSON body + operator headers
    r = c.post(
        "/api/omega-command/omega-portal/omega/endstate/refresh",
        json={},
    )
    assert r.status_code == 200
    call = http.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "http://upstream:8080/omega/endstate/refresh"
    h = call["headers"]
    assert h["X-Operator-Id"] == "ann@kore"
    assert "verify" in h["X-Operator-Permissions"]
    for k in (
        "X-Kore-LICK-Signature",
        "X-Kore-LICK-Timestamp",
        "X-Kore-LICK-Nonce",
        "X-Kore-Actor",
    ):
        assert h[k]
    # structured write with a real body
    http.calls.clear()
    r = c.post(
        "/api/omega-command/omega-portal/omega/remediation/action",
        json={"catalogueId": "OMEGA-05", "action": "rescan", "outcome": "scheduled"},
    )
    assert r.status_code == 200
    assert http.calls[0]["method"] == "POST"
    # non-allowlisted writes stay refused
    assert (
        c.post("/api/omega-command/omega-portal/omega/catalogue", json={}).status_code
        == 404
    )
    assert (
        c.post(
            "/api/omega-command/omega-portal/omega/evidence/submit", json={}
        ).status_code
        == 404
    )


def test_post_requires_session_and_json_body():
    c = _client(_Http())
    assert (
        c.post("/api/omega-command/omega-portal/omega/endstate/refresh").status_code
        == 401
    )
    _login(c)
    r = c.post(
        "/api/omega-command/omega-portal/omega/endstate/refresh",
        data="not-json{",
        content_type="application/json",
    )
    assert r.status_code == 400 and r.get_json()["error"] == "bad_body"


def test_signed_get_with_actor_and_correlation():
    http = _Http(_Resp(status=503, body=b'{"status":"not-ready"}'))
    c = _client(http)
    _login(c)
    r = c.get(
        "/api/omega-command/omega-portal/omega/endstate",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert r.status_code == 503 and r.get_json() == {"status": "not-ready"}
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    assert (
        call["method"] == "GET" and call["url"] == "http://upstream:8080/omega/endstate"
    )
    h = call["headers"]
    assert h["X-Correlation-Id"] == "corr-12345678"
    for k in (
        "X-Kore-LICK-Signature",
        "X-Kore-LICK-Timestamp",
        "X-Kore-LICK-Nonce",
        "X-Kore-Actor",
    ):
        assert h[k]


def test_dynamic_paths_are_validated():
    http = _Http()
    c = _client(http)
    _login(c)
    base = "/api/omega-command/omega-portal/"
    assert c.get(base + "omega/mqsga/audit/aud-123").status_code == 200
    assert c.get(base + "omega/mqsga/audit/aud-123/verify").status_code == 200
    assert c.get(base + "omega/mqsga/subject/OMEGA-05").status_code == 200
    assert c.get(base + "omega/remediation/history/OMEGA-07").status_code == 200
    assert c.get(base + "omega/mqsga/audit/" + "a" * 129).status_code == 404
    assert c.get(base + "omega/mqsga/audit/../../etc").status_code == 404
    assert c.get(base + "omega/evidence/submit").status_code == 404
    assert len(http.calls) == 4


def test_upstream_unreachable():
    c = _client(_Http(exc=requests.ConnectionError()))
    _login(c)
    r = c.get("/api/omega-command/omega-portal/omega/catalogue")
    assert r.status_code == 502 and r.get_json()["error"] == "upstream_unreachable"
