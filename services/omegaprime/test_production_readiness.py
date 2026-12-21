import time
from unittest.mock import Mock

import app
import events
from fastapi.testclient import TestClient


def test_configured_service_bus_is_not_a_delivery_receipt(monkeypatch):
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    publisher = events.EventPublisher("test", "test")
    publisher._sb_sender = Mock()
    assert publisher._last_confirmed == 0
    assert publisher.confirm_transport("test-only") is True
    assert publisher._sb_sender.send_messages.call_count == 1
    assert publisher.confirm_transport("test-only") is True
    assert publisher._sb_sender.send_messages.call_count == 1
    publisher._last_confirmed = time.monotonic() - 61
    publisher._sb_sender.send_messages.side_effect = RuntimeError("test failure")
    assert publisher.confirm_transport("test-only") is False


def test_omega_readiness_requires_both_durable_store_and_confirmed_delivery(
    monkeypatch,
):
    client = TestClient(app.app)
    monkeypatch.setattr(app.dbmod, "get_connection", lambda: object())
    monkeypatch.setattr(app, "_store", type("MssqlStore", (), {})())
    monkeypatch.setattr(app._publisher, "confirm_transport", lambda cid: False)
    assert client.get("/readyz").status_code == 503
    monkeypatch.setattr(app._publisher, "confirm_transport", lambda cid: True)
    assert client.get("/readyz").json()["ready"] is True
    monkeypatch.setattr(app.dbmod, "get_connection", lambda: None)
    assert client.get("/readyz").status_code == 503
    assert client.get("/livez").status_code == 200
