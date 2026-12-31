"""EventBus regression tests; in-memory transport only, no account or broker access."""

import importlib.util
import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch


def load_observability():
    path = (
        Path(__file__).resolve().parents[1]
        / "nostro-services"
        / "common"
        / "korenet_observability.py"
    )
    spec = importlib.util.spec_from_file_location("nostro_eventbus_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_correlated_events_have_distinct_broker_ids_and_exact_resend_is_stable():
    kobs = load_observability()
    messages = []

    class Message:
        def __init__(self, body, **kwargs):
            self.body = body
            self.properties = kwargs

    client = MagicMock()
    sender = (
        client.__enter__.return_value.get_topic_sender.return_value.__enter__.return_value
    )
    sender.send_messages.side_effect = messages.append
    sdk = types.ModuleType("azure.servicebus")
    sdk.ServiceBusClient = MagicMock()
    sdk.ServiceBusClient.from_connection_string.return_value = client
    sdk.ServiceBusMessage = Message

    correlation = "fixture-cycle"
    started = kobs.build_event("nostro.reconcile.started", {}, correlation)
    gap_a = kobs.build_event(
        "nostro.reconcile.coverage_gap", {"currency": "AAA"}, correlation
    )
    gap_b = kobs.build_event(
        "nostro.reconcile.coverage_gap", {"currency": "BBB"}, correlation
    )
    completed = kobs.build_event("nostro.reconcile.completed", {}, correlation)
    # Same envelope re-sent, not a new logical event.
    events = [started, gap_a, gap_b, completed, started]

    with (
        patch.dict(sys.modules, {"azure.servicebus": sdk}),
        patch.object(kobs, "SERVICEBUS_CONNECTION_STRING", "fixture-only"),
    ):
        assert all(kobs._publish_servicebus(event) for event in events)
        client.__enter__.return_value.get_topic_sender.assert_called_with(
            kobs.EVENTBUS_TOPIC
        )

    ids = [msg.properties["message_id"] for msg in messages]
    # Four unique messages in a duplicate-detecting topic, one exact repeat.
    assert len(set(ids)) == 4
    assert ids[0] == ids[-1]
    assert all(msg.properties["correlation_id"] == correlation for msg in messages)
    assert [json.loads(msg.body) for msg in messages] == events
    assert [msg.properties["subject"] for msg in messages] == [
        e["eventType"] for e in events
    ]


def test_publish_failure_stays_false_without_retrying_or_claiming_delivery():
    kobs = load_observability()
    sdk = types.ModuleType("azure.servicebus")
    sdk.ServiceBusClient = MagicMock()
    sdk.ServiceBusClient.from_connection_string.side_effect = RuntimeError(
        "fixture bus failure"
    )
    sdk.ServiceBusMessage = MagicMock()
    event = kobs.build_event("nostro.reconcile.dependency_failed", {}, "fixture-cycle")
    with (
        patch.dict(sys.modules, {"azure.servicebus": sdk}),
        patch.object(kobs, "SERVICEBUS_CONNECTION_STRING", "fixture-only"),
    ):
        assert kobs._publish_servicebus(event) is False
    sdk.ServiceBusClient.from_connection_string.assert_called_once()
    sdk.ServiceBusMessage.assert_not_called()
