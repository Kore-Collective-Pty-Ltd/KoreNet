from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from korenet_infrastructure.middleware import event_bus_connector, event_bus_singleton


@pytest.mark.parametrize(
    ("acknowledgement", "expected_status"),
    [
        (None, "INVALID_RESPONSE"),
        ({}, "INVALID_RESPONSE"),
        ({"status": "ERROR"}, "ERROR"),
        ({"status": "NO_CONNECTION_STRING"}, "NO_CONNECTION_STRING"),
        ({"status": "OK"}, "INVALID_ACKNOWLEDGEMENT"),
        (
            {"status": "OK", "topic": "wrong-topic", "event_id": "test-event"},
            "INVALID_ACKNOWLEDGEMENT",
        ),
        (
            {
                "status": "OK",
                "topic": "korenet-infrastructure-errors",
                "event_id": "wrong-event",
            },
            "INVALID_ACKNOWLEDGEMENT",
        ),
    ],
)
def test_singleton_requires_broker_acknowledgement(
    monkeypatch, acknowledgement, expected_status
) -> None:
    emergency = []
    monkeypatch.setattr(
        event_bus_singleton,
        "get_event_bus",
        lambda: SimpleNamespace(publish=lambda *_: acknowledgement),
    )
    monkeypatch.setattr(
        event_bus_singleton,
        "_emergency_eh_publish",
        lambda *args: emergency.append(args),
    )

    assert (
        event_bus_singleton._publish(
            "korenet-infrastructure-errors", {"event_id": "test-event"}
        )
        is False
    )
    assert len(emergency) == 1
    assert emergency[0][1]["publish_status"] == expected_status


@pytest.mark.parametrize("payload", [{}, {"event_id": "test-event"}])
def test_singleton_accepts_only_confirmed_bus_delivery(monkeypatch, payload) -> None:
    recorded = []
    monkeypatch.setattr(
        event_bus_singleton,
        "get_event_bus",
        lambda: SimpleNamespace(
            publish=lambda *_: {
                "status": "OK",
                "topic": "korenet-infrastructure-errors",
                "event_id": "test-event",
            }
        ),
    )
    monkeypatch.setattr(event_bus_singleton, "_record_publish", recorded.append)

    assert (
        event_bus_singleton._publish("korenet-infrastructure-errors", payload) is True
    )
    assert recorded == ["korenet-infrastructure-errors"]


def test_singleton_surfaces_unavailable_bus(monkeypatch) -> None:
    emergency = []
    monkeypatch.setattr(event_bus_singleton, "get_event_bus", lambda: None)
    monkeypatch.setattr(
        event_bus_singleton,
        "_emergency_eh_publish",
        lambda *args: emergency.append(args),
    )

    assert event_bus_singleton._publish("korenet-infrastructure-errors", {}) is False
    assert emergency[0][1]["publish_status"] == "BUS_UNAVAILABLE"


@pytest.fixture(scope="module")
def api():
    from korenet_infrastructure.api import app as api_module

    return api_module


@pytest.mark.parametrize("acknowledged", [False, None])
def test_api_does_not_report_unacknowledged_eventbus_success(
    api, monkeypatch, acknowledged
) -> None:
    monkeypatch.setattr(event_bus_singleton, "_publish", lambda *_: acknowledged)

    published, reason = api._service_bus_publish("korenet-infrastructure-errors", {})

    assert published is False
    assert reason == "eventbus_publish_failed:unconfirmed"


def test_error_api_preserves_watchdog_trace_and_details(api, monkeypatch) -> None:
    events = []
    monkeypatch.setattr(
        api,
        "_service_bus_publish",
        lambda topic, event: (
            events.append((topic, event)) or True,
            "azure-service-bus-eventbus",
        ),
    )
    payload = {
        "correlationId": "correlation-1",
        "causationId": "cause-1",
        "tenantId": "tenant-1",
        "timestampUtc": "2026-01-01T00:00:00Z",
        "eventType": "watchdog.error",
        "source": "mcp-watchdog",
        "component": "mcp-watchdog",
        "errorCode": "MCP_FIXTURE_DOWN",
        "message": "health failed",
        "details": {"healthReason": "HTTP_503"},
        "topic": "korenet-infrastructure-errors",
    }

    receipt = asyncio.run(api.fleet_publish_error(payload))

    topic, event = events[0]
    assert topic == payload["topic"]
    for field in (
        "correlationId",
        "causationId",
        "tenantId",
        "timestampUtc",
        "eventType",
        "source",
        "component",
        "errorCode",
        "message",
        "details",
    ):
        assert event[field] == payload[field]
    assert receipt["publisher"] == "azure-service-bus-eventbus"


def test_error_api_receipt_identifies_the_published_service_bus_message(
    api, monkeypatch
) -> None:
    monkeypatch.setattr(
        event_bus_connector, "_resolve_conn_str", lambda: "isolated-test"
    )
    connector = event_bus_connector.EventBusConnector()
    monkeypatch.setattr(event_bus_singleton, "get_event_bus", lambda: connector)
    monkeypatch.setattr(event_bus_singleton, "_record_publish", lambda *_: None)
    monkeypatch.setattr(event_bus_connector, "_SB_AVAILABLE", True)

    client_factory = MagicMock()
    message_factory = MagicMock()
    monkeypatch.setattr(
        event_bus_connector, "ServiceBusClient", client_factory, raising=False
    )
    monkeypatch.setattr(
        event_bus_connector, "ServiceBusMessage", message_factory, raising=False
    )
    sender = (
        client_factory.from_connection_string.return_value.__enter__.return_value.get_topic_sender.return_value
    )

    receipt = asyncio.run(
        api.fleet_publish_error(
            {"errorCode": "MCP_FIXTURE_DOWN", "correlationId": "correlation-1"}
        )
    )

    sender.send_messages.assert_called_once_with(message_factory.return_value)
    message_factory.assert_called_once()
    envelope = json.loads(message_factory.call_args.args[0])
    assert receipt["publisher"] == "azure-service-bus-eventbus"
    assert receipt["messageId"] == message_factory.call_args.kwargs["message_id"]
    assert receipt["messageId"] == envelope["event_id"] == envelope["id"]
    assert receipt["sequenceNumber"] is None


def test_error_api_discloses_eventhub_fallback(api, monkeypatch) -> None:
    monkeypatch.setattr(
        api, "_service_bus_publish", lambda *_: (False, "bus unavailable")
    )
    monkeypatch.setattr(api, "_eventhub_publish", lambda *_: (True, "azure-eventhub"))

    receipt = asyncio.run(api.fleet_publish_error({"errorCode": "MCP_FIXTURE_DOWN"}))

    assert receipt["publisher"] == "azure-eventhub"


def test_error_api_rejects_failure_of_both_transports(api, monkeypatch) -> None:
    monkeypatch.setattr(
        api, "_service_bus_publish", lambda *_: (False, "bus unavailable")
    )
    monkeypatch.setattr(api, "_eventhub_publish", lambda *_: (False, "hub unavailable"))

    with pytest.raises(HTTPException) as error:
        asyncio.run(api.fleet_publish_error({"errorCode": "MCP_FIXTURE_DOWN"}))
    assert error.value.status_code == 503
