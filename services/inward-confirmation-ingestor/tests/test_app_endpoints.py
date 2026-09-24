"""Endpoint tests: HMAC auth (fail-closed), ingest, and PCR evidence contract."""

from __future__ import annotations

import hashlib
import hmac
import os

os.environ.setdefault("ICI_WEBHOOK_SECRET", "test-ici-secret")
os.environ.setdefault("ICI_WEBHOOK_AUTH_ENFORCE", "true")

import ici.app as app_module  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from .conftest import MT910_SAMPLE  # noqa: E402

client = TestClient(app_module.app)
UETR = "8280f2a7-90b7-4a52-ae41-afe56f2b1d3f"


def _sign(body: bytes, secret: str = "test-ici-secret") -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_health_ready():
    assert client.get("/health").status_code == 200
    assert client.get("/readyz").json()["ready"] is True


def test_mt910_rejects_missing_signature():
    resp = client.post("/api/v1/inward/mt910", content=MT910_SAMPLE.encode())
    assert resp.status_code == 401


def test_mt910_rejects_bad_signature():
    resp = client.post(
        "/api/v1/inward/mt910",
        content=MT910_SAMPLE.encode(),
        headers={"X-Kore-Signature": "sha256=deadbeef"},
    )
    assert resp.status_code == 401


def test_mt910_ingest_then_evidence_roundtrip():
    body = MT910_SAMPLE.encode()
    resp = client.post(
        "/api/v1/inward/mt910",
        content=body,
        headers={"X-Kore-Signature": _sign(body)},
    )
    assert resp.status_code == 201
    assert resp.json()["bankReference"] == "INWARD-SB-000481"

    # PCR EVIDENCE_SOURCE_URL contract: GET ?uetr= returns the captured evidence.
    ev = client.get(f"/api/v1/evidence?uetr={UETR}")
    assert ev.status_code == 200
    body_json = ev.json()
    assert body_json["bankReference"] == "INWARD-SB-000481"
    assert body_json["source"] == "MT910"


def test_evidence_404_when_unknown():
    resp = client.get("/api/v1/evidence?uetr=00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
    assert resp.json()["found"] is False


def test_evidence_requires_uetr():
    assert client.get("/api/v1/evidence").status_code == 400


def test_gpi_poll_404_when_unconfigured():
    resp = client.post("/api/v1/inward/gpi/poll", json={"uetr": UETR})
    assert resp.status_code == 404
    assert resp.json()["captured"] is False
