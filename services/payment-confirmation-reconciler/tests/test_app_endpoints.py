"""Endpoint tests: webhook auth (fail-closed), request types, historical batch."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import replace

os.environ.setdefault("PCR_WEBHOOK_SECRET", "test-webhook-secret")
os.environ.setdefault("PCR_WEBHOOK_AUTH_ENFORCE", "true")
os.environ.setdefault("TEAMS_WEBHOOK_URL", "https://teams.invalid/test-only")

import pcr.app as app_module  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pcr.models import ConfirmationEvidence, PendingPayment  # noqa: E402

from .conftest import FakeSources  # noqa: E402

client = TestClient(app_module.app)


def _sign(body: bytes, secret: str = "test-webhook-secret") -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_health_ok():
    assert client.get("/health").status_code == 200
    assert client.get("/readyz").json()["ready"] is True


def test_readyz_active_mode_fails_closed_without_dependencies(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "_settings",
        replace(
            app_module._settings,
            mode="active",
            loop_enabled=True,
            swift_gateway_url="",
            sender_bic="",
            lick_key=None,
            pending_source_url="",
            pg_connection_string="",
        ),
    )

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert len(response.json()["issues"]) == 3


def test_readyz_requires_operational_teams_alerting(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "_settings",
        replace(app_module._settings, teams_webhook_url=""),
    )

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["issues"] == [
        "TEAMS_WEBHOOK_URL is required for operational error alerting"
    ]


def test_readyz_active_mode_requires_complete_real_wiring(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "_settings",
        replace(
            app_module._settings,
            mode="active",
            loop_enabled=True,
            swift_gateway_url="http://koreswiftnet/api/SwiftNet/status-request",
            sender_bic="KOREZA2X",
            lick_key="test-lick-key",
            ack_message_format="pacs028",
            pending_source_url="http://settlement/pending",
        ),
    )

    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"ready": True, "issues": []}


def test_webhook_rejects_missing_signature():
    resp = client.post(
        "/api/v1/confirmations/request",
        json={"requestType": "confirmation", "uetr": "U1"},
    )
    assert resp.status_code == 401


def test_webhook_rejects_bad_signature():
    body = json.dumps({"requestType": "confirmation", "uetr": "U1"}).encode()
    resp = client.post(
        "/api/v1/confirmations/request",
        content=body,
        headers={
            "X-Kore-Signature": "sha256=deadbeef",
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 401


def test_webhook_confirmation_confirmed(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "_sources",
        FakeSources(
            evidence={
                "U9": ConfirmationEvidence(
                    uetr="U9", bank_reference="INWARD-9", source="MT910"
                )
            }
        ),
    )
    body = json.dumps({"requestType": "confirmation", "uetr": "U9"}).encode()
    resp = client.post(
        "/api/v1/confirmations/request",
        content=body,
        headers={"X-Kore-Signature": _sign(body), "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "CONFIRMED"
    assert data["bankReference"] == "INWARD-9"


def test_webhook_credit_line_unavailable_failclosed(monkeypatch):
    # No CREDIT_LINE_STATUS_URL configured → fail-closed UNAVAILABLE, never fabricated.
    monkeypatch.setattr(app_module, "_sources", FakeSources())
    body = json.dumps({"requestType": "credit_line", "uetr": "U1"}).encode()
    resp = client.post(
        "/api/v1/confirmations/request",
        content=body,
        headers={"X-Kore-Signature": _sign(body), "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "UNAVAILABLE"
    assert "bankReference" not in data


def test_webhook_unknown_request_type(monkeypatch):
    body = json.dumps({"requestType": "teleport", "uetr": "U1"}).encode()
    resp = client.post(
        "/api/v1/confirmations/request",
        content=body,
        headers={"X-Kore-Signature": _sign(body), "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


def test_webhook_permanent_rejections_emit_structured_error_first(monkeypatch):
    errors = []
    monkeypatch.setattr(
        app_module,
        "emit_error",
        lambda *_args, **kwargs: errors.append(kwargs),
    )
    cases = [
        (
            b'{"requestType":"confirmation","uetr":"U1"}',
            {},
            401,
            "WEBHOOK_AUTHENTICATION_FAILED",
        ),
        (
            b"{broken",
            {"X-Kore-Signature": _sign(b"{broken")},
            400,
            "WEBHOOK_MALFORMED_PAYLOAD",
        ),
        (
            b'{"requestType":"confirmation","uetr":""}',
            {"X-Kore-Signature": _sign(b'{"requestType":"confirmation","uetr":""}')},
            400,
            "WEBHOOK_MISSING_UETR",
        ),
        (
            b'{"requestType":"teleport","uetr":"U1"}',
            {"X-Kore-Signature": _sign(b'{"requestType":"teleport","uetr":"U1"}')},
            400,
            "WEBHOOK_UNKNOWN_REQUEST_TYPE",
        ),
    ]

    for body, headers, expected_status, expected_code in cases:
        errors.clear()
        response = client.post(
            "/api/v1/confirmations/request",
            content=body,
            headers={
                **headers,
                "Content-Type": "application/json",
                "X-Correlation-ID": "correlation-http",
                "X-Causation-ID": "causation-http",
            },
        )
        assert response.status_code == expected_status
        assert errors[0]["code"] == expected_code
        assert errors[0]["correlation_id"] == "correlation-http"
        assert errors[0]["causation_id"] == "causation-http"


def test_historical_batch(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "_sources",
        FakeSources(
            pending=[PendingPayment(uetr="P1", age_minutes=90)],
            evidence={
                "C1": ConfirmationEvidence(
                    uetr="C1", bank_reference="R1", source="gpi:ACCC"
                )
            },
        ),
    )
    resp = client.post(
        "/api/v1/confirmations/reconcile/historical",
        json={"uetrs": ["C1", "P1", "UNKNOWN"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["processed"] == 3
    assert data["counts"]["CONFIRMED"] == 1
    assert data["counts"]["UNCONFIRMED"] == 1
    assert data["counts"]["NOT_FOUND"] == 1


def test_historical_requires_uetrs():
    resp = client.post("/api/v1/confirmations/reconcile/historical", json={"uetrs": []})
    assert resp.status_code == 400
