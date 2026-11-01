import importlib
from unittest.mock import Mock

import app
import eventfabric
import memory
import pytest
import trust
from fastapi.testclient import TestClient


def test_explicit_sql_mode_is_durable_for_all_scopes_without_redis(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_BACKEND_MODE", "sqlserver")
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setattr(memory.db, "is_configured", lambda: True)
    connect = Mock(return_value=object())
    monkeypatch.setattr(memory.db, "get_pool", connect)
    fabric = memory.MemoryFabric()
    assert fabric.backends() == {
        "session": "SqlBackend",
        "agent": "SqlBackend",
        "org": "SqlBackend",
    }
    assert fabric.degraded() == []
    connect.assert_called_once()


def test_sql_mode_does_not_silently_fall_back_or_ignore_conflicting_cache(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_BACKEND_MODE", "sqlserver")
    monkeypatch.setenv("REDIS_URL", "redis://test")
    with pytest.raises(ValueError, match="cannot also configure"):
        memory.MemoryFabric()
    monkeypatch.delenv("REDIS_URL")
    monkeypatch.setattr(memory.db, "is_configured", lambda: False)
    with pytest.raises(ValueError, match="requires its approved"):
        memory.MemoryFabric()
    monkeypatch.setattr(memory.db, "is_configured", lambda: True)
    monkeypatch.setattr(
        memory.db, "get_pool", Mock(side_effect=RuntimeError("unreachable"))
    )
    with pytest.raises(RuntimeError, match="unreachable"):
        memory.MemoryFabric()


def test_production_trust_cannot_generate_ephemeral_keys(monkeypatch):
    monkeypatch.setenv("KORENET_TRUST_REQUIRE_CONFIGURED", "true")
    monkeypatch.delenv("KORENET_LICK_KEY", raising=False)
    with pytest.raises(trust.TrustError, match="production trust policy"):
        trust._load_key("KORENET_LICK_KEY")


def test_explicit_domain_derivation_is_stable_and_separate_from_lick(monkeypatch):
    monkeypatch.setenv("KORENET_TRUST_REQUIRE_CONFIGURED", "true")
    monkeypatch.setenv(
        "KORENET_LICK_KEY", "test-only-stable-master-material-0123456789"
    )
    monkeypatch.setenv("KORENET_SIGNING_KEY_DERIVATION", "lick-domain-v1")
    monkeypatch.setattr(trust, "_ephemeral", trust._ephemeral)
    monkeypatch.setattr(trust, "_engine", None)
    first, ephemeral = trust.get_engine()
    token = first.mint_koreid("test", 0, [])
    monkeypatch.setattr(trust, "_engine", None)
    second, other_ephemeral = trust.get_engine()
    assert second.verify_koreid(token)["sub"] == "test"
    assert ephemeral is False and other_ephemeral is False
    assert first._sk != first._lk


def test_configured_sink_is_not_confirmed_delivery(monkeypatch):
    monkeypatch.setattr(
        eventfabric.EventPublisher, "_init_cloud_sinks", lambda self: None
    )
    publisher = eventfabric.EventPublisher("test")
    sink = Mock()
    sink.name = "servicebus"
    publisher._cloud_sinks = [sink]
    assert publisher.describe_sinks() == ["stdout", "servicebus"]
    assert publisher.delivery_confirmed("servicebus") is False
    publisher.emit("test.readiness", "test-correlation")
    assert publisher.delivery_confirmed("servicebus") is True
    sink.publish.side_effect = RuntimeError("test transport failure")
    publisher.emit("test.readiness", "test-correlation")
    assert publisher.delivery_confirmed("servicebus") is False


def test_readiness_rejects_volatile_or_unconfirmed_backends(monkeypatch):
    monkeypatch.setattr(
        app._memory,
        "backends",
        lambda: {
            "session": "InMemoryBackend",
            "agent": "SqlBackend",
            "org": "SqlBackend",
        },
    )
    monkeypatch.setattr(app._memory, "degraded", lambda: [])
    monkeypatch.setattr(app._registry, "backend", lambda: "SqlBackend")
    monkeypatch.setattr(app, "_trust_ephemeral", False)
    monkeypatch.setattr(app._publisher, "delivery_confirmed", lambda name: False)
    monkeypatch.setattr(app.db, "readiness", lambda: True)
    response = TestClient(app.app).get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["memoryDurable"] is False
    assert response.json()["checks"]["serviceBusDeliveryConfirmed"] is False


def test_readiness_requires_real_database_and_transport_checks(monkeypatch):
    monkeypatch.setattr(
        app._memory,
        "backends",
        lambda: {"session": "SqlBackend", "agent": "SqlBackend", "org": "SqlBackend"},
    )
    monkeypatch.setattr(app._memory, "degraded", lambda: [])
    monkeypatch.setattr(app._registry, "backend", lambda: "SqlBackend")
    monkeypatch.setattr(app, "_trust_ephemeral", False)
    monkeypatch.setattr(
        app._publisher, "delivery_confirmed", lambda name: name == "servicebus"
    )
    monkeypatch.setattr(app.db, "readiness", lambda: True)
    response = TestClient(app.app).get("/readyz")
    assert response.status_code == 200 and response.json()["ready"] is True
    monkeypatch.setattr(app.db, "readiness", lambda: False)
    assert TestClient(app.app).get("/readyz").status_code == 503
