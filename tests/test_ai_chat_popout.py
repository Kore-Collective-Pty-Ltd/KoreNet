from __future__ import annotations

import importlib.util
from pathlib import Path

from flask import Flask

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "services" / "shared" / "ai_chat_popout.py"
SPEC = importlib.util.spec_from_file_location("shared_ai_chat_popout", MODULE_PATH)
assert SPEC and SPEC.loader
chat = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(chat)


class _Response:
    status_code = 200
    text = ""

    @staticmethod
    def json():
        return {
            "reply": "Verified reply",
            "agentId": "benjii-prime",
            "correlationId": "corr-123",
        }


def test_chat_proxies_to_canonical_agent_contract(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _Response()

    monkeypatch.setattr(chat.requests, "post", fake_post)
    monkeypatch.setattr(
        chat,
        "KORENET_API_URL",
        "http://korenet-api.default.svc.cluster.local:8080",
    )
    app = Flask(__name__)
    app.secret_key = "test-only"
    chat.register(app, brand="Admin", service="admin-portal")

    response = app.test_client().post(
        "/ai-chat/api/chat",
        json={"prompt": "Find a document", "persona": "benjii"},
        headers={
            "Authorization": "Bearer portal-token",
            "X-Correlation-ID": "corr-123",
        },
    )

    assert response.status_code == 200
    assert response.get_json()["primary"]["data"]["reply"] == "Verified reply"
    assert calls[0][0] == (
        "http://korenet-api.default.svc.cluster.local:8080/api/v1/agent/chat"
    )
    assert calls[0][1]["json"] == {
        "message": "Find a document",
        "agentId": "benjii-prime",
        "agentName": "Benjii Prime",
        "model": "",
        "history": [],
        "correlationId": "corr-123",
    }
    assert calls[0][1]["headers"]["Authorization"] == "Bearer portal-token"
    assert calls[0][1]["headers"]["Accept"] == "application/json"


def test_agent_chat_url_accepts_api_v1_base(monkeypatch):
    monkeypatch.setattr(chat, "KORENET_API_URL", "https://api.korenet.cloud/api/v1/")
    assert chat._agent_chat_url() == "https://api.korenet.cloud/api/v1/agent/chat"


def test_chat_rejects_empty_prompt_without_upstream_call(monkeypatch):
    def fail_post(*args, **kwargs):
        raise AssertionError("empty prompts must not reach the upstream API")

    monkeypatch.setattr(chat.requests, "post", fail_post)
    app = Flask(__name__)
    chat.register(app)

    response = app.test_client().post("/ai-chat/api/chat", json={"prompt": "  "})

    assert response.status_code == 400
    assert response.get_json()["error"] == "prompt_required"


def test_chat_uses_injected_service_secret_without_browser_bearer(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return _Response()

    monkeypatch.setattr(chat.requests, "post", fake_post)
    monkeypatch.setenv("KORENET_SERVICE_SECRET", "test-service-secret")
    app = Flask(__name__)
    chat.register(app)

    response = app.test_client().post(
        "/ai-chat/api/chat", json={"prompt": "Check service auth"}
    )

    assert response.status_code == 200
    assert calls[0][1]["headers"]["X-KoreNet-Service-Key"] == "test-service-secret"


def test_widget_handles_expired_sessions_explicitly():
    script = chat._widget_js()
    assert "'Accept': 'application/json'" in script
    assert "Your session expired. Sign in again" in script


def test_all_portal_chat_modules_match_shared_source():
    expected = MODULE_PATH.read_bytes()
    copies = sorted((ROOT / "services").glob("*/ai_chat_popout.py"))

    assert len(copies) == 29
    assert all(path.read_bytes() == expected for path in copies)
