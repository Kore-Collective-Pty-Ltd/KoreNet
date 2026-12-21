import hashlib
import hmac
import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_escrow_webhook():
    spec = importlib.util.spec_from_file_location(
        "escrow_webhook_app", REPO_ROOT / "services/escrow-webhook/app.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_health_responds_without_webhook_secret(monkeypatch):
    monkeypatch.delenv("ESCROW_WEBHOOK_SECRET", raising=False)
    module = _load_escrow_webhook()

    client = module.app.test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"


def test_webhooks_fail_closed_without_secret(monkeypatch):
    monkeypatch.delenv("ESCROW_WEBHOOK_SECRET", raising=False)
    module = _load_escrow_webhook()

    client = module.app.test_client()
    response = client.post(
        "/webhook/escrow/lock",
        json={"escrow_id": "esc-001", "amount": "100", "currency": "ZAR"},
        headers={"X-Escrow-Signature": "invalid"},
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Missing or invalid signature"


def test_webhook_accepts_valid_signature(monkeypatch):
    monkeypatch.setenv("ESCROW_WEBHOOK_SECRET", "unit-test-secret")
    module = _load_escrow_webhook()

    payload = {"escrow_id": "esc-001", "amount": "100", "currency": "ZAR"}
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode()
    signature = hmac.new(b"unit-test-secret", payload_bytes, hashlib.sha256).hexdigest()

    client = module.app.test_client()
    response = client.post(
        "/webhook/escrow/lock",
        data=payload_bytes,
        content_type="application/json",
        headers={"X-Escrow-Signature": signature},
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "received_and_recorded"
