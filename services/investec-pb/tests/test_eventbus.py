"""Tests for the fail-safe Service Bus error routing — no Azure required."""

from __future__ import annotations

import os
import sys

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# services/ siblings each own a top-level eventbus.py. In a combined pytest
# session the first suite to import wins, so purge and re-prepend before ours.
for _name in ("app", "config", "eventbus", "investec_client"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import eventbus  # noqa: E402


def test_publish_error_degrades_to_log_only_without_namespace(monkeypatch):
    # No SERVICE_BUS_NAMESPACE_FQDN configured -> not enabled, returns False, never raises.
    monkeypatch.setattr(eventbus, "_NAMESPACE", "")
    assert eventbus.enabled() is False
    assert (
        eventbus.publish_error("cid-1", "TEST_CODE", "test message", context={"k": "v"})
        is False
    )


def test_publish_error_never_raises_even_if_send_fails(monkeypatch):
    # Force "enabled", but make the client getter blow up -> still must not raise.
    monkeypatch.setattr(eventbus, "_NAMESPACE", "ns.servicebus.windows.net")
    monkeypatch.setattr(eventbus, "_SDK_AVAILABLE", True)

    def _boom():
        raise RuntimeError("no azure here")

    monkeypatch.setattr(eventbus, "_get_client", _boom)
    # publish_error calls _get_client(); the RuntimeError must be swallowed.
    try:
        result = eventbus.publish_error("cid-2", "CODE", "msg")
    except Exception as exc:  # pragma: no cover - the whole point is this never fires
        raise AssertionError(f"publish_error raised: {exc}")
    assert result is False


def test_enabled_false_when_sdk_unavailable(monkeypatch):
    monkeypatch.setattr(eventbus, "_NAMESPACE", "ns.servicebus.windows.net")
    monkeypatch.setattr(eventbus, "_SDK_AVAILABLE", False)
    assert eventbus.enabled() is False
