"""Tests for emit_error_event error-visibility routing.

Correction: DLT, bank, settlement, compliance, infrastructure and vault
failures must be written to the transactional outbox, sent through Azure
Service Bus, and reported to the Teams operations channel — never logged
and dropped.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.api import _sovereign_gate as gate
import korenet_infrastructure.api.business_module_base as bmb
from korenet_infrastructure.middleware import event_bus_singleton


@pytest.fixture()
def routed(monkeypatch):
    """Capture the three routing hops without touching real infra."""
    calls = {"outbox": [], "bus": [], "teams": []}

    monkeypatch.setattr(
        bmb,
        "persist_event",
        lambda module, action, entity_id, payload: (
            calls["outbox"].append((module, action, entity_id, payload)) or "evt-1"
        ),
    )

    class _Bus:
        status = "OK"

        def publish(self, topic, payload):
            calls["bus"].append((topic, payload))
            return {"status": self.status, "topic": topic}

    bus = _Bus()
    monkeypatch.setattr(event_bus_singleton, "get_event_bus", lambda: bus)
    monkeypatch.setattr(event_bus_singleton, "get_teams", lambda: None)
    return calls, bus


def test_routes_to_outbox_and_category_topic(routed):
    calls, _ = routed
    event = gate.emit_error_event(
        code="SETTLEMENT_FAILED",
        message="interbank leg refused",
        category="settlement",
        correlation_id="corr-1",
        source="test",
    )

    assert len(calls["outbox"]) == 1
    module, action, entity_id, payload = calls["outbox"][0]
    assert module == "sovereign-error-events"
    assert action == "ERROR:SETTLEMENT_FAILED"
    assert entity_id == "corr-1"
    assert payload["error"]["code"] == "SETTLEMENT_FAILED"

    assert calls["bus"] == [("korenet-settlement-errors", event)]


def test_category_maps_to_correct_topic(routed):
    calls, _ = routed
    for category, topic in (
        ("payment", "korenet-payment-errors"),
        ("compliance", "korenet-compliance-errors"),
        ("infrastructure", "korenet-infrastructure-errors"),
        ("vault", "korenet-vault-errors"),
        ("settlement", "korenet-settlement-errors"),
    ):
        calls["bus"].clear()
        gate.emit_error_event(
            code="X", message="m", category=category,
            correlation_id="c", source="test",
        )
        assert calls["bus"][0][0] == topic


def test_teams_fallback_when_bus_unacknowledged(routed, monkeypatch):
    calls, bus = routed
    bus.status = "NO_CONNECTION_STRING"

    posted = []

    class _Teams:
        def send_to_teams(self, channel, message, card_data=None):
            posted.append((channel, message))
            return {"status": "OK"}

    monkeypatch.setattr(event_bus_singleton, "get_teams", lambda: _Teams())

    gate.emit_error_event(
        code="DLT_FAILED",
        message="destination chain finality not reached",
        category="settlement",
        correlation_id="corr-2",
        source="test",
    )
    assert posted and posted[0][0] == "PASA Settlement"
    assert "DLT_FAILED" in posted[0][1]


def test_never_raises_when_all_routes_fail(monkeypatch):
    monkeypatch.setattr(
        bmb,
        "persist_event",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down")),
    )
    monkeypatch.setattr(
        event_bus_singleton,
        "get_event_bus",
        lambda: (_ for _ in ()).throw(RuntimeError("bus init failed")),
    )
    monkeypatch.setattr(
        event_bus_singleton,
        "get_teams",
        lambda: (_ for _ in ()).throw(RuntimeError("teams init failed")),
    )
    event = gate.emit_error_event(
        code="EVERYTHING_DOWN",
        message="all routing failed",
        category="infrastructure",
        correlation_id="corr-3",
        source="test",
    )
    assert event["error"]["code"] == "EVERYTHING_DOWN"
    assert event["topic"] == "korenet-infrastructure-errors"
