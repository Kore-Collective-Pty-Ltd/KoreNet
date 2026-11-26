"""Tests for the read-only cards / vaults / crypto / capital-markets desks console."""

from __future__ import annotations

import base64
import json
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))

import workflow_fabric as wf  # noqa: E402
from consoles import assets_desks as ad  # noqa: E402
from flask import Flask  # noqa: E402

ALL_ENV = [
    ad.LICK_KEY_ENV,
    "KORENET_BEARER_TOKEN",
    "KORENET_SERVICE_SECRET",
    *(s.url_env for s in ad.SOURCES.values()),
]


class _Resp:
    def __init__(self, status=200, body=b'{"ok":true}'):
        self.status_code = status
        self.content = body


class _Http:
    def __init__(self, resp=None, exc=None):
        self.calls = []
        self.resp = resp or _Resp()
        self.exc = exc

    def request(self, method, url, headers=None, timeout=None, **_):
        self.calls.append({"method": method, "url": url, "headers": headers})
        if self.exc:
            raise self.exc
        return self.resp


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ALL_ENV:
        monkeypatch.delenv(name, raising=False)


def _configure(monkeypatch, **extra):
    monkeypatch.setenv(ad.LICK_KEY_ENV, "k")
    monkeypatch.setenv("CARDPORTAL_URL", "http://cardportal:8080/")
    monkeypatch.setenv("KORENET_API_URL", "http://api:8080/api/v1")
    monkeypatch.setenv("KOREBRIDGE_URL", "http://bridge:8080")
    monkeypatch.setenv("KORECHAIN_SETTLEMENT_URL", "http://chain:8080")
    monkeypatch.setenv("KORECUSTODY_URL", "http://custody:8080")
    monkeypatch.setenv("TIER_ONE_TRADING_URL", "http://t1:8080")
    for k, v in extra.items():
        monkeypatch.setenv(k, v)


def _app(http):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    ad.register(app, page=lambda t, a, b: f"<h1>{t}</h1>{b}", http=http)
    return app


def _client(http, roles=("admin",)):
    c = _app(http).test_client()
    if roles is not None:
        with c.session_transaction() as s:
            s["user"] = {"email": "ops@kore", "name": "Ops", "roles": list(roles)}
    return c


def test_nav_and_page_render():
    assert ad.NAV == [("Operations", "Assets Desks", "/assets-desks")]
    r = _client(_Http(), roles=None).get("/assets-desks")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "<h1>Assets Desks</h1>" in html
    assert "/api/assets-desks/" in html
    assert "korenet_api/api/v1/vaults" in html


def test_requires_session_and_role(monkeypatch):
    _configure(monkeypatch)
    http = _Http()
    assert _client(http, roles=None).get("/api/assets-desks/sources").status_code == 401
    r = _client(http, roles=("m365_user",)).get(
        "/api/assets-desks/korebridge/health/ready"
    )
    assert r.status_code == 403
    assert http.calls == []


def test_sources_reports_missing_dependencies():
    r = _client(_Http()).get("/api/assets-desks/sources")
    assert r.status_code == 200
    body = r.get_json()
    assert body["executionMode"] == "read-only"
    rows = {s["key"]: s for s in body["sources"]}
    assert rows["cardportal"]["missing"] == ["CARDPORTAL_URL", ad.LICK_KEY_ENV]
    assert rows["cardportal"]["optionalForSomePaths"] == ["KORENET_BEARER_TOKEN"]
    assert all(a["label"] and a["reason"] for a in body["disabledActions"])


def test_activation_required_names_missing_url(monkeypatch):
    monkeypatch.setenv(ad.LICK_KEY_ENV, "k")
    http = _Http()
    r = _client(http).get("/api/assets-desks/korebridge/api/v1/sovereign-stack/status")
    assert r.status_code == 503
    body = r.get_json()
    assert body["error"] == "activation_required"
    assert body["missing"] == ["KOREBRIDGE_URL"]
    assert http.calls == []


def test_activation_required_names_missing_lick_key(monkeypatch):
    monkeypatch.setenv("KOREBRIDGE_URL", "http://bridge:8080")
    r = _client(_Http()).get("/api/assets-desks/korebridge/health/ready")
    assert r.status_code == 503
    assert r.get_json()["missing"] == [ad.LICK_KEY_ENV]


def test_activation_required_for_path_specific_token(monkeypatch):
    _configure(monkeypatch)
    http = _Http()
    r = _client(http).get("/api/assets-desks/cardportal/api/ecosystem-control/overview")
    assert r.status_code == 503
    assert r.get_json()["missing"] == ["KORENET_BEARER_TOKEN"]
    r = _client(http).get("/api/assets-desks/tier_one/api/workspace/position-notes")
    assert r.get_json()["missing"] == ["KORENET_SERVICE_SECRET"]
    assert http.calls == []


def test_signed_proxy_headers_and_passthrough(monkeypatch):
    _configure(monkeypatch)
    http = _Http(_Resp(200, b'{"vaults":[]}'))
    r = _client(http).get(
        "/api/assets-desks/korenet_api/api/v1/vaults?page=1&pageSize=50&currency=ZAR",
        headers={"X-Correlation-Id": "corr-12345678"},
    )
    assert r.status_code == 200
    assert r.get_json() == {"vaults": []}
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    call = http.calls[0]
    assert call["method"] == "GET"
    path = "/api/v1/vaults?page=1&pageSize=50&currency=ZAR"
    assert call["url"] == "http://api:8080" + path
    h = call["headers"]
    assert h["X-Correlation-Id"] == "corr-12345678"
    actor = json.loads(base64.urlsafe_b64decode(h["X-Kore-Actor"] + "=="))
    assert actor["sub"] == "ops@kore" and actor["roles"] == ["admin"]
    expected = wf.sign(
        "k",
        "GET",
        path,
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected
    assert "Authorization" not in h


def test_generates_correlation_id_and_bearer(monkeypatch):
    _configure(monkeypatch, KORENET_BEARER_TOKEN="tok")
    http = _Http()
    r = _client(http).get(
        "/api/assets-desks/cardportal/api/ecosystem-control/overview",
        headers={"X-Correlation-Id": "bad id!"},
    )
    assert r.status_code == 200
    h = http.calls[0]["headers"]
    assert h["Authorization"] == "Bearer tok"
    assert len(h["X-Correlation-Id"]) == 36
    assert r.headers["X-Correlation-Id"] == h["X-Correlation-Id"]


def test_service_key_for_position_notes(monkeypatch):
    _configure(monkeypatch, KORENET_SERVICE_SECRET="svc")
    http = _Http()
    r = _client(http).get("/api/assets-desks/tier_one/api/workspace/position-notes")
    assert r.status_code == 200
    assert http.calls[0]["headers"]["X-KoreNet-Service-Key"] == "svc"
    assert http.calls[0]["url"] == "http://t1:8080/api/workspace/position-notes"


def test_upstream_status_passthrough(monkeypatch):
    _configure(monkeypatch)
    http = _Http(_Resp(503, b'{"verified":false}'))
    r = _client(http).get("/api/assets-desks/cardportal/health/dlt")
    assert r.status_code == 503
    assert r.get_json() == {"verified": False}


def test_unreachable_returns_502(monkeypatch):
    _configure(monkeypatch)
    http = _Http(exc=requests.ConnectionError("down"))
    r = _client(http).get("/api/assets-desks/korecustody/readyz")
    assert r.status_code == 502
    body = r.get_json()
    assert body["error"] == "upstream_unreachable"
    assert body["source"] == "services/korecustody"


@pytest.mark.parametrize(
    "url",
    [
        "/api/assets-desks/unknown/readyz",
        "/api/assets-desks/korebridge/api/v1/omega777/transfer",
        "/api/assets-desks/korenet_api/api/korechain/settlement/initiate",
        "/api/assets-desks/korenet_api/api/v1/treasury/crypto/abc/execute",
        "/api/assets-desks/korecustody/api/v1/instructions/x/settle",
        "/api/assets-desks/cardportal/api/bff/vaults/v1/deposit",
        "/api/assets-desks/korecustody/api/v1/accounts/../admin",
    ],
)
def test_non_allow_listed_paths_rejected(monkeypatch, url):
    _configure(monkeypatch)
    http = _Http()
    assert _client(http).get(url).status_code == 404
    assert http.calls == []


def test_bad_query_rejected(monkeypatch):
    _configure(monkeypatch)
    http = _Http()
    r = _client(http).get("/api/assets-desks/korenet_api/api/v1/vaults?foo=1")
    assert r.status_code == 400
    r = _client(http).get("/api/assets-desks/korenet_api/api/v1/vaults?owner=a%26b%3Dc")
    assert r.status_code == 400
    assert http.calls == []


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_no_write_methods(monkeypatch, method):
    _configure(monkeypatch)
    http = _Http()
    r = getattr(_client(http), method)("/api/assets-desks/korebridge/health/ready")
    assert r.status_code == 405
    assert http.calls == []


def test_registered_routes_are_get_only():
    app = _app(_Http())
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith(("/assets-desks", "/api/assets-desks")):
            assert rule.methods - {"GET", "HEAD", "OPTIONS"} == set()
