from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = SERVICE_ROOT / "operational_fanout.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "operational_fanout_test", MODULE_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class _Context:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, *_args):
        return False


class _Sender:
    def __init__(self, sent):
        self.sent = sent

    def send_messages(self, message):
        self.sent.append(message)


class _Client:
    def __init__(self, topics, sent):
        self.topics = topics
        self.sent = sent

    def get_topic_sender(self, *, topic_name):
        self.topics.append(topic_name)
        return _Context(_Sender(self.sent))


class _Response:
    status_code = 202

    def raise_for_status(self):
        return None


def test_route_incident_fans_out_to_eventbus_and_teams(monkeypatch):
    module = _load_module()
    monkeypatch.setenv("SERVICE_BUS_CONNECTION_STRING", "Endpoint=sb://test/")
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    topics = []
    sent = []
    posts = []

    monkeypatch.setattr(
        module.ServiceBusClient,
        "from_connection_string",
        lambda _connection: _Context(_Client(topics, sent)),
    )
    monkeypatch.setattr(
        module.requests,
        "post",
        lambda url, json, timeout: posts.append((url, json, timeout)) or _Response(),
    )

    result = module.route_incident(
        event_type="banking.backend.error",
        message="backend unavailable",
        correlation_id="corr-1",
        causation_id="GET /accounts",
        severity="HIGH",
        category="infrastructure",
    )

    assert topics == ["korenet-infrastructure-errors"]
    assert len(sent) == 1
    assert posts[0][0] == "https://example.invalid/teams"
    assert posts[0][2] == 10
    assert result == {
        "eventBusTopic": "korenet-infrastructure-errors",
        "teamsStatus": 202,
    }


def test_route_incident_fails_closed_when_eventbus_fails(monkeypatch):
    module = _load_module()
    monkeypatch.setenv("SERVICE_BUS_CONNECTION_STRING", "Endpoint=sb://test/")
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    monkeypatch.setattr(
        module.ServiceBusClient,
        "from_connection_string",
        lambda _connection: (_ for _ in ()).throw(RuntimeError("bus down")),
    )

    with pytest.raises(module.IncidentRoutingError, match="EventBus publish failed"):
        module.route_incident(
            event_type="banking.backend.error",
            message="backend unavailable",
            correlation_id="corr-2",
            causation_id="GET /accounts",
            severity="HIGH",
            category="infrastructure",
        )


def test_validate_fanout_config_requires_both_destinations(monkeypatch):
    module = _load_module()
    monkeypatch.delenv("SERVICE_BUS_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("TEAMS_WEBHOOK_URL", raising=False)

    with pytest.raises(RuntimeError, match="SERVICE_BUS_CONNECTION_STRING"):
        module.validate_fanout_config()
