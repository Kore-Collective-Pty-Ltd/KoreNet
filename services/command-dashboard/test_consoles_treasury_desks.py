"""Tests for the read-only treasury / settlement / ledger / nostro desks console."""

from __future__ import annotations

import base64
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import treasury_desks as td  # noqa: E402
from flask import Flask  # noqa: E402

FULL_ENV = {
    "TREASURY_DESKS_LICK_KEY": "k",
    "KORETREASURY_URL": "http://koretreasury:8080",
    "KORESETTLE_URL": "http://koresettle:8080/",
    "KORERECON_OPS_URL": "http://korerecon-ops:8080",
    "GLOBAL_LEDGER_SYNC_URL": "http://global-sync:8080",
    "KORENET_API_URL": "https://api.example/api/v1",
    "KORENET_API_AGENT_KEY": "agent-key",
}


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
        self.calls.append({"method": method, "url": url, "headers": headers})
        if self.exc:
            raise self.exc
        return self.resp


def _app(http, env=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    td.register(
        app,
        page=lambda t, a, b: f"<h1>{t}</h1>{b}",
        env=FULL_ENV if env is None else env,
        http=http,
    )
    return app


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "ann@kore", "name": "Ann", "roles": ["treasury"]}


def test_nav_and_page_render():
    assert td.NAV == [("Treasury", "Treasury & Settlement Desks", "/treasury-desks")]
    html = _app(_Http()).test_client().get("/treasury-desks").get_data(as_text=True)
    assert (
        "Treasury &amp; Settlement Desks" in html
        or "Treasury & Settlement Desks" in html
    )
    assert "/api/treasury-desks/" in html
    assert "disabled" in html


def test_page_has_no_state_changing_calls():
    body = td._BODY
    assert "method:'POST'" not in body and 'method:"POST"' not in body
    for word in (
        "Idempotency-Key",
        "/transfer'",
        "/settle'",
        "/finalize'",
        "/release'",
    ):
        assert word not in body
    for paths in (src["paths"] for src in td.SOURCES.values()):
        for path in paths:
            last = path.rsplit("/", 1)[-1]
            assert last not in {
                "settle",
                "transfer",
                "finalize",
                "release",
                "debit",
                "credit",
            }


def test_proxy_requires_session():
    http = _Http()
    client = _app(http).test_client()
    assert client.get("/api/treasury-desks/treasury/readyz").status_code == 401
    assert client.get("/api/treasury-desks/sources").status_code == 401
    assert http.calls == []


def test_only_get_is_allowed():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    for verb in (client.post, client.put, client.delete):
        assert (
            verb("/api/treasury-desks/settlement/api/v1/settlements").status_code == 405
        )
    assert http.calls == []


def test_rejects_paths_outside_allow_list():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    for url in (
        "/api/treasury-desks/settlement/api/v1/settlements/abc/settle",
        "/api/treasury-desks/treasury/api/v1/accounts/a/debit",
        "/api/treasury-desks/nostro-recon/api/reconcile/incidents/1/close",
        "/api/treasury-desks/unknown/readyz",
        "/api/treasury-desks/treasury/../admin",
    ):
        assert client.get(url).status_code == 404, url
    assert http.calls == []


def test_rejects_unlisted_query_parameters():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    r = client.get("/api/treasury-desks/recon-cases/api/v1/cases?action=resolve")
    assert r.status_code == 400
    r = client.get("/api/treasury-desks/recon-cases/api/v1/cases?status=a%26b")
    assert r.status_code == 400
    assert http.calls == []


def test_activation_required_names_missing_variables():
    env = {k: v for k, v in FULL_ENV.items() if k != "KORENET_API_AGENT_KEY"}
    env.pop("KORESETTLE_URL")
    http = _Http()
    client = _app(http, env=env).test_client()
    _login(client)
    r = client.get("/api/treasury-desks/settlement/api/v1/queue")
    assert r.status_code == 503
    assert r.get_json()["error"] == "activation_required"
    assert r.get_json()["missing"] == ["KORESETTLE_URL"]
    r = client.get("/api/treasury-desks/nostro-recon/api/reconcile/stats")
    assert r.get_json()["missing"] == ["KORENET_API_AGENT_KEY"]
    sources = client.get("/api/treasury-desks/sources").get_json()
    assert sources["treasury"]["state"] == "configured"
    assert sources["settlement"] == {
        "label": td.SOURCES["settlement"]["label"],
        "state": "activation_required",
        "missing": ["KORESETTLE_URL"],
    }
    assert http.calls == []


def test_missing_lick_key_blocks_every_source():
    env = {k: v for k, v in FULL_ENV.items() if k != "TREASURY_DESKS_LICK_KEY"}
    client = _app(_Http(), env=env).test_client()
    _login(client)
    r = client.get("/api/treasury-desks/treasury/readyz")
    assert r.status_code == 503
    assert r.get_json()["missing"] == ["TREASURY_DESKS_LICK_KEY"]


def test_signs_and_forwards_identity_and_correlation():
    http = _Http(_Resp(200, b'{"cases":[]}'))
    client = _app(http).test_client()
    _login(client)
    r = client.get(
        "/api/treasury-desks/recon-cases/api/v1/cases?status=OPEN",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    h = call["headers"]
    assert call["method"] == "GET"
    assert call["url"] == "http://korerecon-ops:8080/api/v1/cases?status=OPEN"
    assert h["X-Correlation-Id"] == "corr-12345678"
    assert "X-Api-Key" not in h
    actor = json.loads(
        base64.urlsafe_b64decode(
            h["X-Kore-Actor"] + "=" * (-len(h["X-Kore-Actor"]) % 4)
        )
    )
    assert actor["sub"] == "ann@kore"
    expected = wf.sign(
        "k",
        "GET",
        "/api/v1/cases?status=OPEN",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected


def test_korenet_api_sources_send_agent_key_and_strip_api_v1_suffix():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    client.get(
        "/api/treasury-desks/settlement-reporting/api/v1/settlement/pending?window=24h"
    )
    client.get("/api/treasury-desks/nostro-recon/api/reconcile/incidents")
    assert (
        http.calls[0]["url"]
        == "https://api.example/api/v1/settlement/pending?window=24h"
    )
    assert http.calls[1]["url"] == "https://api.example/api/reconcile/incidents"
    assert all(c["headers"]["X-Api-Key"] == "agent-key" for c in http.calls)


def test_invalid_correlation_is_replaced():
    http = _Http()
    client = _app(http).test_client()
    _login(client)
    r = client.get(
        "/api/treasury-desks/treasury/readyz", headers={"X-Correlation-Id": "bad id"}
    )
    cid = http.calls[0]["headers"]["X-Correlation-Id"]
    assert cid != "bad id" and r.headers["X-Correlation-Id"] == cid


def test_upstream_status_and_body_pass_through_unchanged():
    http = _Http(_Resp(503, b'{"status":"not-ready"}'))
    client = _app(http).test_client()
    _login(client)
    r = client.get("/api/treasury-desks/treasury/readyz")
    assert r.status_code == 503
    assert r.get_json() == {"status": "not-ready"}


def test_unreachable_upstream_returns_502():
    client = _app(_Http(exc=requests.ConnectionError("down"))).test_client()
    _login(client)
    r = client.get("/api/treasury-desks/ledger-sync/api/v1/sync/status")
    assert r.status_code == 502
    assert r.get_json()["error"] == "upstream_unreachable"
    assert r.get_json()["source"] == "ledger-sync"
