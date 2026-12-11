"""Tests for the AILE engine blueprint — upstream calls, JWT mint, writes, recommendations."""

from __future__ import annotations

import io
import json
import os
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(__file__))

import aile_engine as eng  # noqa: E402
from flask import Flask  # noqa: E402


class _FakeResp:
    def __init__(self, status=200, payload=None):
        self.status = status
        self._payload = payload or {}

    def read(self, *a):
        return json.dumps(self._payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _FakeUrlopen:
    def __init__(self, responses=None, exc=None):
        self.calls = []
        self.responses = responses or {}
        self.exc = exc

    def __call__(self, req, timeout=None):
        path = req.full_url.replace("http://", "")
        path = "/" + path.split("/", 1)[1] if "/" in path else "/"
        self.calls.append({"url": req.full_url, "method": req.get_method(),
                           "headers": dict(req.header_items()),
                           "data": req.data})
        if self.exc:
            raise self.exc
        spec = self.responses.get(path, (200, {}))
        status, payload = spec
        if status >= 400:
            raise urllib.error.HTTPError(
                req.full_url, status, "err", {},
                io.BytesIO(json.dumps(payload).encode()))
        return _FakeResp(status, payload)


def _app(monkeypatch, responses=None, exc=None):
    fake = _FakeUrlopen(responses, exc)
    monkeypatch.setattr(eng.urllib.request, "urlopen", fake)
    app = Flask(__name__)
    eng.register_engine(app)
    app.secret_key = "t"
    return app.test_client(), fake


def test_hub_merges_foundation_and_intel(monkeypatch):
    client, fake = _app(monkeypatch, {
        "/api/v1/command-center": (200, {"cash_position": {"account_count": 3}}),
        "/api/v1/corridors": (200, {"count": 2, "corridors": [{"name": "USD-ZAR"}]}),
        "/api/v1/tos/liquidity-coverage": (200, {"coverage": {"lcr": "1.4"}}),
    })
    r = client.get("/api/v1/hub")
    assert r.status_code == 200
    body = r.get_json()
    assert body["cash_position"]["account_count"] == 3
    assert body["count"] == 2
    assert body["coverage"]["lcr"] == "1.4"
    assert not body["degraded"]


def test_hub_marks_degraded_on_upstream_failure(monkeypatch):
    client, _ = _app(monkeypatch, {
        "/api/v1/command-center": (200, {"ok": True}),
        "/api/v1/corridors": (503, {"error": "down"}),
        "/api/v1/tos/liquidity-coverage": (200, {}),
    })
    r = client.get("/api/v1/hub")
    assert r.status_code == 200
    assert "intel" in r.get_json()["degraded"]


def test_jwt_signed_request_to_omega_source(monkeypatch):
    monkeypatch.setenv("KORENET_JWT_SECRET", "s3cret")
    client, fake = _app(monkeypatch, {"/api/v1/tos/positions": (200, {"positions": []})})
    r = client.get("/api/v1/positions")
    assert r.status_code == 200
    tos_calls = [c for c in fake.calls if "omega10" in c["url"]]
    assert tos_calls
    auth = tos_calls[0]["headers"].get("Authorization", "")
    assert auth.startswith("Bearer ")
    parts = auth[7:].split(".")
    assert len(parts) == 3


def test_omega_source_without_secret_returns_503(monkeypatch):
    monkeypatch.delenv("KORENET_JWT_SECRET", raising=False)
    client, _ = _app(monkeypatch, {})
    r = client.get("/api/v1/positions")
    assert r.status_code == 200
    assert "tos" in r.get_json()["degraded"]


def test_pool_create_forwards_body(monkeypatch):
    client, fake = _app(monkeypatch, {"/api/v1/reserves": (201, {"pool_id": "P1"})})
    r = client.post("/api/v1/pools", json={
        "pool_id": "P1", "currency": "USD", "scope_type": "entity",
        "scope_key": "KID-1", "target": "1000"})
    assert r.status_code == 201
    assert r.get_json()["pool_id"] == "P1"
    call = [c for c in fake.calls if c["url"].endswith("/api/v1/reserves")][0]
    assert call["method"] == "POST"
    assert json.loads(call["data"])["pool_id"] == "P1"


def test_pool_allocate_posts_amount(monkeypatch):
    client, fake = _app(monkeypatch,
                        {"/api/v1/reserves/P1/allocate": (200, {"allocated": "500"})})
    r = client.post("/api/v1/pools/P1/allocate", json={"amount": "500"})
    assert r.status_code == 200
    call = fake.calls[-1]
    assert call["url"].endswith("/reserves/P1/allocate")
    assert json.loads(call["data"]) == {"amount": "500"}


def test_intelligence_op_allowlist(monkeypatch):
    client, _ = _app(monkeypatch, {})
    r = client.post("/api/v1/intelligence/nope", json={})
    assert r.status_code == 404
    assert "funding-assess" in r.get_json()["valid"]


def test_analyze_engine_allowlist(monkeypatch):
    client, _ = _app(monkeypatch, {})
    r = client.post("/api/v1/analyze/evil", json={})
    assert r.status_code == 404


def test_recommendations_generate_synthesizes_shortfalls(monkeypatch):
    client, _ = _app(monkeypatch, {
        "/api/v1/reserves": (200, {"pools": [{"pool_id": "P1"}],
                                   "shortfalls": [{"pool_id": "P1", "shortfall": "250"}]}),
        "/api/v1/tos/funding-gaps": (200, {"gaps": []}),
        "/api/v1/tos/concentration": (200, {}),
        "/api/v1/tos/proposals": (200, {"proposals": []}),
    })
    r = client.post("/api/v1/recommendations/generate", json={})
    assert r.status_code == 200
    body = r.get_json()
    assert body["generated"] == 1
    rec = body["recommendations"][0]
    assert rec["kind"] == "pool:allocate"
    assert rec["target"]["pool_id"] == "P1"
    assert rec["params"]["amount"] == "250"
    assert rec["state"] == "proposed"


def test_recommendation_execute_allocates(monkeypatch):
    responses = {
        "/api/v1/reserves": (200, {"pools": [], "shortfalls": [
            {"pool_id": "P1", "shortfall": "250"}]}),
        "/api/v1/tos/funding-gaps": (200, {"gaps": []}),
        "/api/v1/tos/concentration": (200, {}),
        "/api/v1/tos/proposals": (200, {"proposals": []}),
        "/api/v1/reserves/P1/allocate": (200, {"balance": "1250"}),
    }
    client, fake = _app(monkeypatch, responses)
    rec = client.post("/api/v1/recommendations/generate",
                      json={}).get_json()["recommendations"][0]
    r = client.post(f"/api/v1/recommendations/{rec['id']}/execute", json={})
    assert r.status_code == 200
    body = r.get_json()
    assert body["executed"] is True
    assert body["recommendation"]["state"] == "executed"
    assert any("/reserves/P1/allocate" in c["url"] for c in fake.calls)


def test_recommendation_execute_unknown_404(monkeypatch):
    client, _ = _app(monkeypatch, {})
    r = client.post("/api/v1/recommendations/REC-NOPE/execute", json={})
    assert r.status_code == 404


def test_audit_trail_records_calls(monkeypatch):
    client, _ = _app(monkeypatch, {
        "/api/v1/reserves": (200, {"pools": []}),
    })
    client.get("/api/v1/pools")
    r = client.get("/api/v1/audit")
    entries = r.get_json()["entries"]
    assert entries
    assert any(e["path"] == "/api/v1/reserves" for e in entries)


def test_sources_health_endpoint(monkeypatch):
    client, _ = _app(monkeypatch, {
        "/healthz": (200, {"ok": True}),
        "/readyz": (200, {"ok": True}),
    })
    r = client.get("/api/v1/sources")
    assert r.status_code == 200
    body = r.get_json()
    assert "sources" in body
    assert set(body["sources"]) == {"foundation", "intel", "tos", "liqrisk", "eff"}


def test_upstream_unreachable_marked_degraded(monkeypatch):
    client, _ = _app(monkeypatch, exc=OSError("conn refused"))
    r = client.get("/api/v1/hub")
    assert r.status_code == 200
    body = r.get_json()
    assert len(body["degraded"]) == 3
