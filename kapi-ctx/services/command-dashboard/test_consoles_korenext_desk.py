"""Tests for the read-only KoreNext Desk console."""

from __future__ import annotations

import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))

from consoles import korenext_desk as desk  # noqa: E402
from flask import Flask  # noqa: E402

ENV = {"KORENEXT_DESK_LICK_KEY": "k", "KORENEXT_URL": "http://upstream:8080/"}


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

    def request(self, method, url, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "headers": headers})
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
    assert desk.NAV == [("Operations", "KoreNext Desk", "/korenext-desk")]
    html = _client(_Http()).get("/korenext-desk").get_data(as_text=True)
    assert "/api/korenext-desk/" in html and "disabled" in html
    assert "method:" not in desk._BODY.replace("method:'GET'", "")


def test_requires_session():
    c = _client(_Http())
    assert c.get("/api/korenext-desk/sources").status_code == 401
    assert (
        c.get(
            "/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr"
        ).status_code
        == 401
    )


def test_sources_report_activation_dependencies():
    c = _client(_Http(), env={})
    _login(c)
    body = c.get("/api/korenext-desk/sources").get_json()
    assert body["korenext"]["state"] == "activation_required"
    assert set(body["korenext"]["missing"]) == {
        "KORENEXT_URL",
        "KORENEXT_DESK_LICK_KEY",
    }
    r = c.get("/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr")
    assert r.status_code == 503 and r.get_json()["error"] == "activation_required"


def test_rejects_unlisted_paths_queries_and_methods():
    http = _Http()
    c = _client(http)
    _login(c)
    assert c.get("/api/korenext-desk/korenext/api/v1/execute").status_code == 404
    assert (
        c.get(
            "/api/korenext-desk/nope/api/v1/korenext/uetr/sync-status/uetr"
        ).status_code
        == 404
    )
    assert (
        c.get(
            "/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr?x=1"
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr"
        ).status_code
        == 405
    )
    assert http.calls == []


def test_signed_get_with_actor_and_correlation():
    http = _Http(_Resp(status=503, body=b'{"status":"not-ready"}'))
    c = _client(http)
    _login(c)
    r = c.get(
        "/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert r.status_code == 503 and r.get_json() == {"status": "not-ready"}
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    assert (
        call["method"] == "GET"
        and call["url"] == "http://upstream:8080/api/v1/korenext/uetr/sync-status/uetr"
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


def test_non_json_upstream_body_keeps_its_content_type():
    c = _client(_Http(_Resp(body=b"Healthy", content_type="text/plain")))
    _login(c)
    r = c.get("/api/korenext-desk/korenext/health/ready")
    assert r.status_code == 200 and r.get_data() == b"Healthy"
    assert r.mimetype == "text/plain"


def test_upstream_unreachable():
    c = _client(_Http(exc=requests.ConnectionError()))
    _login(c)
    r = c.get("/api/korenext-desk/korenext/api/v1/korenext/uetr/sync-status/uetr")
    assert r.status_code == 502 and r.get_json()["error"] == "upstream_unreachable"


def test_search_paths_are_validated():
    http = _Http()
    c = _client(http)
    _login(c)
    base = "/api/korenext-desk/korenext/api/v1/korenext/uetr/"
    assert (
        c.get(base + "search/eb6305c9-1f7f-49de-aed0-16487c27b42d").status_code == 200
    )
    assert c.get(base + "search-by-kore-id/KORE-123.a").status_code == 200
    assert c.get(base + "search/not-a-uetr").status_code == 404
    assert c.get(base + "search-by-kore-id/" + "a" * 65).status_code == 404
    assert c.get(base + "batch-search").status_code == 404
    assert len(http.calls) == 2
