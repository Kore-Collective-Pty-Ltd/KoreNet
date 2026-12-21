from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from flask import Flask

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "superadmin-dashboard"
MODULE_PATH = SERVICE / "truthful_pages.py"
SPEC = importlib.util.spec_from_file_location("superadmin_truthful_pages", MODULE_PATH)
assert SPEC and SPEC.loader
truthful = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = truthful
SPEC.loader.exec_module(truthful)


class _Response:
    def __init__(self, status_code=200, payload=None, content_type="application/json"):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._payload = payload if payload is not None else {}
        self.headers = {"Content-Type": content_type}

    def json(self):
        return self._payload


def _app():
    app = Flask(__name__)

    def render_page(_title, _active_page, content):
        return content

    truthful.register_truthful_pages(app, render_page)
    return app


def test_every_legacy_operational_page_is_intercepted():
    expected = {
        "/",
        "/modules",
        "/users",
        "/payments",
        "/transactions",
        "/settlements",
        "/treasury",
        "/crypto",
        "/cards",
        "/bonds",
        "/ncds",
        "/vaults",
        "/compliance",
        "/audit",
        "/blockchain",
        "/gateways",
        "/bridges",
        "/mesh",
        "/sentinel",
        "/identity",
        "/settings",
        "/api-docs",
    }

    assert set(truthful.PAGE_SOURCES) == expected


def test_upstream_payload_is_rendered_with_provenance_and_redaction(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return _Response(
            payload={
                "source": "Treasury",
                "timestamp": "2026-08-11T00:00:00Z",
                "totalAccounts": 0,
                "accounts": [],
                "apiKey": "must-not-render",
            }
        )

    monkeypatch.setattr(truthful.requests, "get", fake_get)
    monkeypatch.setenv("KORENET_API_URL", "http://korenet-api:8080/api/v1")
    monkeypatch.setenv("KORENET_SERVICE_SECRET", "fixture-service-credential")

    response = (
        _app()
        .test_client()
        .get("/treasury", headers={"X-Correlation-ID": "corr-truthful-123"})
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "VERIFIED UPSTREAM RESPONSE AVAILABLE" in body
    assert "source=KoreNet.API/api/v1/treasury/overview" in body
    assert "upstreamSource=Treasury" in body
    assert "corr-truthful-123" in body
    assert "must-not-render" not in body
    assert "[REDACTED]" in body
    assert calls[0][0] == "http://korenet-api:8080/api/v1/treasury/overview"
    assert (
        calls[0][1]["headers"]["X-KoreNet-Service-Key"] == "fixture-service-credential"
    )


def test_upstream_failure_renders_data_unavailable_without_fake_values(monkeypatch):
    monkeypatch.setattr(
        truthful.requests,
        "get",
        lambda *_args, **_kwargs: _Response(
            status_code=404, payload={"detail": "Not Found"}
        ),
    )

    response = _app().test_client().get("/payments")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "DATA UNAVAILABLE" in body
    assert "KoreNet.API returned HTTP 404" in body
    for fabricated in ("1,847", "$4.2M", "99.8%", "KORE-TXN-"):
        assert fabricated not in body


def test_removed_write_routes_never_return_synthetic_success():
    client = _app().test_client()

    for path in sorted(truthful.REMOVED_WRITE_PATHS):
        response = client.post(path, json={"amount": 100})
        payload = response.get_json()
        assert response.status_code == 410
        assert payload["error"] == "LOCAL_EXECUTION_SURFACE_REMOVED"
        assert payload["movesMoney"] is False
        assert payload["executed"] is False
        assert "transactionId" not in payload
        assert "cardId" not in payload
        assert "tradeId" not in payload


def test_production_entrypoint_is_truthful_app_and_service_auth_is_secret_backed():
    dockerfile = (SERVICE / "Dockerfile").read_text(encoding="utf-8")
    manifest = (SERVICE / "k8s.yaml").read_text(encoding="utf-8")

    # app.py is retained as a compatibility entrypoint and is guarded separately by
    # test_no_fabricated_write_endpoints, which requires it to exist and be fail-closed.
    # The "app:app" assertion below is what keeps it out of production.
    assert '"truthful_app:app"' in dockerfile
    assert '"app:app"' not in dockerfile
    assert "name: KORENET_SERVICE_SECRET" in manifest
    assert "name: korenet-secrets" in manifest
    assert "key: KORENET_SERVICE_SECRET" in manifest
    assert (
        'value: "/health,/healthz,/health/ready,/readyz,/metrics,/api/apex/integration-status"'
        in manifest
    )
    assert "path: /readyz" in manifest
    assert manifest.count("path: /healthz") == 2
