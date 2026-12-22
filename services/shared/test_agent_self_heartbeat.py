"""Tests for the shared fleet agent self-heartbeat emitter."""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import sys
import types
from pathlib import Path

import agent_self_heartbeat as ash


class _Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_resolve_identity_prefers_explicit_canonical_agent_id():
    identity = ash.resolve_identity(
        "benjii-prime",
        {
            "FLEET_AGENT_KEY": "benjii-prime",
            "FLEET_AGENT_ID": "8d24ea6f-a117-424c-88e9-1cbf04b67cd3",
            "FLEET_AGENT_DISPLAY_NAME": "Benjii Prime",
        },
    )

    assert identity.agent_key == "benjii-prime"
    assert identity.agent_id == "8d24ea6f-a117-424c-88e9-1cbf04b67cd3"
    assert identity.display_name == "Benjii Prime"


def test_manifest_identity_reads_teams_manifest_bot_id(tmp_path):
    bot_id = "8d24ea6f-a117-424c-88e9-1cbf04b67cd3"
    (tmp_path / "manifest.json").write_text(
        json.dumps({"id": bot_id, "name": {"short": "Benjii Prime"}, "bots": [{"botId": bot_id}]}),
        encoding="utf-8",
    )

    identity = ash.resolve_identity(
        "benjii-prime",
        {"FLEET_AGENT_MANIFEST": str(tmp_path)},
    )

    assert identity.agent_id == bot_id
    assert identity.display_name == "Benjii Prime"
    assert identity.manifest_path.endswith("manifest.json")


def test_config_prefers_per_agent_lick_key():
    per_agent = "agent-key"
    shared = "shared-key"
    cfg = ash.load_config_from_env(
        "benjii-prime",
        env={
            "FLEET_AGENT_KEY": "benjii-prime",
            "LICK_KEY_BENJII_PRIME": per_agent,
            "LICK_HMAC_KEY": shared,
        },
    )

    assert cfg.lick_key == b"agent-key"
    assert cfg.lick_key_scope == "agent"


def test_config_accepts_existing_korenet_servicebus_connection_alias():
    cfg = ash.load_config_from_env(
        "graph-agent",
        env={
            "FLEET_AGENT_KEY": "graph-agent",
            "KORENET_SERVICEBUS_CONNECTION": "Endpoint=sb://example.servicebus.windows.net/;SharedAccessKeyName=x;SharedAccessKey=y",
        },
    )

    assert cfg.service_bus_connection_string.startswith("Endpoint=sb://example")


def test_bus_sender_prefers_explicit_connection_string_over_workload_identity(monkeypatch):
    calls = {}

    class FakeCredential:
        def __init__(self):
            calls["credential"] = True

    class FakeServiceBusClient:
        def __init__(self, *args):
            calls["namespace_args"] = args

        @classmethod
        def from_connection_string(cls, connection_string):
            calls["connection_string"] = connection_string
            return cls()

        def get_topic_sender(self, topic_name):
            calls["topic"] = topic_name
            return object()

    azure_module = types.ModuleType("azure")
    azure_module.__path__ = []
    identity_module = types.ModuleType("azure.identity")
    identity_module.DefaultAzureCredential = FakeCredential
    servicebus_module = types.ModuleType("azure.servicebus")
    servicebus_module.ServiceBusClient = FakeServiceBusClient
    monkeypatch.setitem(sys.modules, "azure", azure_module)
    monkeypatch.setitem(sys.modules, "azure.identity", identity_module)
    monkeypatch.setitem(sys.modules, "azure.servicebus", servicebus_module)

    cfg = ash.load_config_from_env(
        "quantum-satellite-mesh",
        env={
            "FLEET_AGENT_KEY": "quantum-satellite-mesh",
            "SERVICE_BUS_NAMESPACE_FQDN": "example.servicebus.windows.net",
            "AZURE_SERVICEBUS_CONNECTION_STRING": "Endpoint=sb://example.servicebus.windows.net/;SharedAccessKeyName=x;SharedAccessKey=y",
        },
    )
    emitter = ash.AgentSelfHeartbeatEmitter(cfg)

    assert emitter._get_bus_sender() is not None
    assert calls["connection_string"].startswith("Endpoint=sb://example")
    assert "credential" not in calls
    assert calls["topic"] == "sentinel-events"


def test_envelope_is_self_published():
    cfg = ash.load_config_from_env(
        "benjii-prime",
        env={
            "FLEET_AGENT_KEY": "benjii-prime",
            "FLEET_AGENT_ID": "agent-1",
            "AGENT_SELF_HEARTBEAT_ENABLED": "false",
        },
    )
    emitter = ash.AgentSelfHeartbeatEmitter(cfg)

    envelope = emitter._envelope()

    assert envelope["agentId"] == "agent-1"
    assert envelope["publisherAgentId"] == "agent-1"
    assert envelope["source"] == "self"
    assert envelope["correlationId"]


def test_http_post_sends_self_and_valid_lick_headers(monkeypatch):
    seen = {}

    def fake_urlopen(req, timeout=None):
        seen["url"] = req.full_url
        seen["headers"] = dict(req.header_items())
        seen["body"] = req.data
        return _Resp(b"{}")

    monkeypatch.setattr(ash.urllib.request, "urlopen", fake_urlopen)
    key = "agent-key"
    cfg = ash.load_config_from_env(
        "benjii-prime",
        env={
            "FLEET_AGENT_KEY": "benjii-prime",
            "FLEET_AGENT_ID": "agent-1",
            "LICK_KEY_BENJII_PRIME": key,
            "FLEET_API_BASE_URL": "http://fastapi:8080",
        },
    )
    emitter = ash.AgentSelfHeartbeatEmitter(cfg)

    result = emitter._post_http(emitter._envelope())

    assert result["ok"] is True
    assert seen["url"] == "http://fastapi:8080/api/v1/fleet/agents/agent-1/heartbeat"
    headers = {k.lower(): v for k, v in seen["headers"].items()}
    assert headers["x-heartbeat-source"] == "self"
    assert headers["x-publisher-agent-id"] == "agent-1"
    canonical = json.dumps({}, separators=(",", ":"), ensure_ascii=False)
    expected = hmac.new(
        b"agent-key",
        f"{canonical}\n{headers['x-lick-ts']}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    assert headers["x-kore-agent-id"] == "benjii-prime"
    assert headers["x-lick-sig"] == expected
    assert headers["x-kore-lick-signature"] == expected
    assert headers["x-kore-lick-nonce"]


def test_bus_publish_includes_publisher_agent_application_property(monkeypatch):
    sent = []

    class FakeMessage:
        def __init__(self, body, **kwargs):
            self.body = body
            self.kwargs = kwargs
            self.application_properties = kwargs.get("application_properties") or {}

    class FakeBusModule:
        ServiceBusMessage = FakeMessage

    class FakeSender:
        def send_messages(self, message):
            sent.append(message)

    monkeypatch.setitem(sys.modules, "azure.servicebus", FakeBusModule)
    cfg = ash.load_config_from_env(
        "benjii-prime",
        env={
            "FLEET_AGENT_KEY": "benjii-prime",
            "FLEET_AGENT_ID": "agent-1",
            "SERVICE_BUS_NAMESPACE_FQDN": "example.servicebus.windows.net",
        },
    )
    emitter = ash.AgentSelfHeartbeatEmitter(cfg)
    monkeypatch.setattr(emitter, "_get_bus_sender", lambda: FakeSender())

    result = emitter._publish_bus(emitter._envelope())

    assert result == {"attempted": True, "ok": True}
    assert sent[0].kwargs["subject"] == "agent.heartbeat"
    assert sent[0].application_properties["publisherAgentId"] == "agent-1"
    payload = json.loads(sent[0].body)
    assert payload["publisherAgentId"] == "agent-1"
    assert payload["source"] == "self"


def test_wave2_python_services_embed_shared_emitter_and_canonical_identity():
    repo = Path(__file__).resolve().parents[2]
    expectations = {
        "services/livinci-orchestrator/main.py": "livinci-codex",
        "services/qsm-relay/qsm_relay/app.py": "quantum-satellite-mesh",
    }

    for relative, agent_key in expectations.items():
        source = (repo / relative).read_text(encoding="utf-8")
        assert "agent_self_heartbeat" in source
        assert agent_key in source


def test_wave2_images_copy_shared_emitter():
    repo = Path(__file__).resolve().parents[2]
    dockerfiles = [
        "services/livinci-orchestrator/Dockerfile",
        "services/qsm-relay/Dockerfile",
    ]

    for relative in dockerfiles:
        source = (repo / relative).read_text(encoding="utf-8")
        assert "shared/agent_self_heartbeat.py" in source or "services/shared/agent_self_heartbeat.py" in source


def test_wave2_deployments_carry_canonical_registry_identity_and_lick_reference():
    repo = Path(__file__).resolve().parents[2]
    expectations = {
        "deploy/k8s/livinci-orchestrator.yaml": (
            "livinci-codex",
            "6d201236-5ab5-4ac1-b36c-8f902fbdfe3d",
            "livinci-orchestrator:77.7.7@sha256:",
        ),
        "deploy/k8s/qsm-relay.yaml": (
            "quantum-satellite-mesh",
            "ed9e6eda-e675-4a43-aedb-88c094d2c25b",
            "qsm-relay:1.2.0@sha256:",
        ),
        "services/teams-inbound-responder/k8s/deployment.yaml": (
            "graph-agent",
            "ec240c51-f030-4c33-8691-55d7a9dffb0b",
            "life-wave2-20261211@sha256:",
        ),
    }

    for relative, (agent_key, agent_id, canonical_image) in expectations.items():
        manifest = (repo / relative).read_text(encoding="utf-8")
        assert f'value: "{agent_key}"' in manifest
        assert f'value: "{agent_id}"' in manifest
        assert "FLEET_API_BASE_URL" in manifest
        assert "KORE_LICK_HMAC_KEY" in manifest
        assert canonical_image in manifest
