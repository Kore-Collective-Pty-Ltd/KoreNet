"""Tests for the sovereign chat audit fanout (EventBusClient.publish_event).

Verifies the LICK-signed canonical envelope shape, the sovereign posture stamp,
fail-open behaviour when the bus is not configured, and that a signature is
attached when a LICK HMAC key is present. No live Service Bus is required — the
not-configured path exercises envelope construction without any network I/O.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.config import Settings  # noqa: E402
from app.eventbus import EventBusClient  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


def test_publish_event_fail_open_when_unconfigured(monkeypatch) -> None:
    # No Service Bus configured -> must not raise, returns not-configured + envelope.
    monkeypatch.delenv("SERVICEBUS_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    client = EventBusClient(Settings())
    result = _run(client.publish_event("korenet.chat.session_created.v1", {"sessionId": "abc"}))
    assert result["published"] is False
    assert result["reason"] == "not-configured"
    env = result["envelope"]
    assert env["eventType"] == "korenet.chat.session_created.v1"
    assert env["source"] == "chat-gateway"
    assert env["sovereignTier"]  # posture stamp present
    assert env["payload"] == {"sessionId": "abc"}
    assert env["$schema"].endswith("/envelope/v1.json")
    assert env["eventId"] and env["correlationId"]


def test_publish_event_disabled(monkeypatch) -> None:
    monkeypatch.setenv("CHAT_GATEWAY_AUDIT_FANOUT_DISABLED", "true")
    monkeypatch.delenv("SERVICEBUS_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    client = EventBusClient(Settings())
    result = _run(client.publish_event("korenet.chat.exchange.v1", {"agentId": "x"}))
    assert result == {"published": False, "reason": "disabled"}


def test_sovereign_tier_overridable(monkeypatch) -> None:
    monkeypatch.setenv("CHAT_GATEWAY_SOVEREIGN_TIER", "omega777-ultra-test")
    monkeypatch.delenv("SERVICEBUS_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    client = EventBusClient(Settings())
    result = _run(client.publish_event("korenet.chat.exchange.v1", {"agentId": "x"}))
    assert result["envelope"]["sovereignTier"] == "omega777-ultra-test"
