"""Tests for the Chat & Teams collaboration console."""

from __future__ import annotations

import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))

from consoles import collaboration as co  # noqa: E402
from flask import Flask  # noqa: E402

FULL_ENV = {
    "AZURE_TENANT_ID": "tenant",
    "AZURE_CLIENT_ID": "client",
    "AZURE_CLIENT_SECRET": "secret",
    "TEAMS_TEAM_ID": "team-1",
    "TEAMS_OPS_CHANNEL_ID": "chan-ops",
}


class _Resp:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


class _Http:
    def __init__(self, responses=None, exc=None):
        self.calls = []
        self.responses = list(responses or [])
        self.exc = exc

    def request(self, method, url, **kw):
        self.calls.append({"method": method, "url": url, **kw})
        if self.exc:
            raise self.exc
        return self.responses.pop(0)


def _client(env, http):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    co.register_collaboration(
        app, page=lambda t, a, b: f"<h1>{t}</h1>{b}", env=env, http=http
    )
    return app.test_client()


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ops@kore", "name": "Ops", "roles": ["ops"]}


def test_nav_and_page_use_governed_fabric_proxy():
    assert co.NAV == [("Operations", "Collaboration", "/collaboration")]
    html = _client({}, _Http()).get("/collaboration").get_data(as_text=True)
    assert "/api/workflow-fabric/" in html
    assert "ops.notice.publish" in html
    assert "Idempotency-Key" in html
    assert 'id="co-direct" disabled' in html
    assert "ops.teams.channel.post" in html
    assert "FABRIC+'actions'" in html


def test_channels_requires_session():
    http = _Http()
    r = _client(FULL_ENV, http).get("/api/collaboration/channels")
    assert r.status_code == 401
    assert http.calls == []


def test_channels_reports_missing_graph_credentials_as_activation_required():
    http = _Http()
    c = _client({"TEAMS_TEAM_ID": "team-1"}, http)
    _login(c)
    r = c.get(
        "/api/collaboration/channels", headers={"X-Correlation-Id": "corr-1234567"}
    )
    j = r.get_json()
    assert r.status_code == 503
    assert j["error"] == "activation_required"
    assert j["missing"] == ["AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET"]
    assert j["directPost"]["action"] == "ops.teams.channel.post"
    assert r.headers["X-Correlation-Id"] == "corr-1234567"
    assert http.calls == []


def test_channels_reads_graph_metadata_with_correlation():
    http = _Http(
        [
            _Resp(200, {"access_token": "tok", "expires_in": 3600}),
            _Resp(200, {"id": "chan-ops", "displayName": "KoreNet Ops"}),
        ]
    )
    c = _client(FULL_ENV, http)
    _login(c)
    r = c.get(
        "/api/collaboration/channels", headers={"X-Correlation-Id": "corr-1234567"}
    )
    j = r.get_json()
    assert r.status_code == 200
    assert j["channels"]["ops"]["state"] == "ready"
    assert j["channels"]["ops"]["displayName"] == "KoreNet Ops"
    assert j["channels"]["treasury"] == {
        "env": "TEAMS_TREASURY_CHANNEL_ID",
        "state": "activation_required",
    }
    graph = http.calls[1]
    assert graph["method"] == "GET"
    assert graph["url"].startswith(
        "https://graph.microsoft.com/v1.0/teams/team-1/channels/chan-ops?"
    )
    assert "/messages" not in graph["url"]
    assert graph["headers"]["Authorization"] == "Bearer tok"
    assert graph["headers"]["X-Correlation-Id"] == "corr-1234567"
    assert all(call["method"] in ("GET", "POST") for call in http.calls)
    assert http.calls[0]["url"].endswith("/tenant/oauth2/v2.0/token")


def test_channels_returns_502_when_graph_unreachable():
    c = _client(FULL_ENV, _Http(exc=requests.ConnectionError("down")))
    _login(c)
    r = c.get("/api/collaboration/channels")
    assert r.status_code == 502
    assert r.get_json()["error"] == "graph_unreachable"
    assert r.headers["X-Correlation-Id"]


def test_channels_returns_502_when_token_rejected():
    c = _client(FULL_ENV, _Http([_Resp(401)]))
    _login(c)
    r = c.get("/api/collaboration/channels")
    assert r.status_code == 502
    assert r.get_json()["error"] == "graph_auth_failed"


def test_module_registers_no_write_routes():
    app = Flask(__name__)
    co.register_collaboration(app, page=lambda t, a, b: b, env={}, http=_Http())
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith("collaboration"):
            assert rule.methods - {"GET", "HEAD", "OPTIONS"} == set()
