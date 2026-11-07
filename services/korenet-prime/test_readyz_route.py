"""Regression: /readyz must exist and must not hide degraded SQL or trust."""

import types
from unittest.mock import Mock

import app
import eventfabric
import pytest
from fastapi.testclient import TestClient
from readiness import check_dependencies

import db


def dependencies():
    return (
        types.SimpleNamespace(
            backends=lambda: {"agent": "SqlBackend", "org": "SqlBackend"}
        ),
        types.SimpleNamespace(backend=lambda: "SqlServerBackend"),
        Mock(),
    )


def test_readyz_returns_503_not_404_with_volatile_backends():
    response = TestClient(app.app).get(
        "/readyz", headers={"X-Correlation-ID": "route-test"}
    )
    assert response.status_code == 503
    body = response.json()
    assert body["service"] == "korenet-prime"
    assert body["ready"] is False
    assert body["correlationId"] == "route-test"
    assert body["checks"]["durableMemory"] is False


def test_readyz_returns_200_only_when_every_real_check_passes(monkeypatch):
    mem, registry, publisher = dependencies()
    publisher.check_servicebus.return_value = True
    monkeypatch.setattr(app, "_memory", mem)
    monkeypatch.setattr(app, "_registry", registry)
    monkeypatch.setattr(app, "_publisher", publisher)
    monkeypatch.setattr(app, "_trust_ephemeral", False)
    monkeypatch.setattr(db, "check_connection", Mock(return_value=True))
    response = TestClient(app.app).get("/readyz")
    assert response.status_code == 200
    assert all(response.json()["checks"].values())
    publisher.check_servicebus.assert_called_once()


@pytest.mark.parametrize("failed", ["database", "audit", "trust", "memory", "registry"])
def test_readiness_rejects_each_failed_dependency(monkeypatch, failed):
    mem, registry, publisher = dependencies()
    publisher.check_servicebus.return_value = failed != "audit"
    check = Mock(return_value=failed != "database")
    monkeypatch.setattr(db, "check_connection", check)
    if failed == "memory":
        mem.backends = lambda: {"agent": "InMemoryBackend", "org": "InMemoryBackend"}
    if failed == "registry":
        registry.backend = lambda: "InMemoryBackend"
    checks = check_dependencies(mem, registry, failed == "trust", publisher, "cid")
    assert not all(checks.values())
    if failed in ("memory", "registry"):
        check.assert_not_called()
    if failed != "audit":
        publisher.check_servicebus.assert_not_called()


@pytest.mark.parametrize("component", ["database", "audit"])
def test_dependency_exception_is_redacted_and_reported(monkeypatch, component):
    mem, registry, publisher = dependencies()
    monkeypatch.setattr(db, "check_connection", Mock(return_value=True))
    publisher.check_servicebus.return_value = True
    if component == "database":
        monkeypatch.setattr(
            db, "check_connection", Mock(side_effect=RuntimeError("SECRET"))
        )
    else:
        publisher.check_servicebus.side_effect = RuntimeError("SECRET")
    assert (
        check_dependencies(mem, registry, False, publisher, "cid")[component] is False
    )
    args = publisher.emit.call_args
    assert "SECRET" not in str(args)
    assert args.args[2]["reasonType"] == "RuntimeError"
    assert args.kwargs["causation_id"] == "cid"


def test_database_probe_never_initializes_schema_and_closes_connection(monkeypatch):
    connection = Mock()
    connection.execute.return_value.fetchone.return_value = ("approved",)
    driver = types.SimpleNamespace(connect=Mock(return_value=connection))
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", driver)
    monkeypatch.setattr(db, "_SQL_CONN", "offline-not-real-credentials")
    monkeypatch.setenv("KORENET_SQL_EXPECTED_DATABASE", "approved")
    assert db.check_connection() is True
    driver.connect.assert_called_once_with(
        "offline-not-real-credentials", autocommit=True, timeout=10
    )
    connection.execute.assert_called_once_with("SELECT DB_NAME()")
    connection.close.assert_called_once()


def test_audit_probe_requires_actual_broker_send(monkeypatch):
    monkeypatch.setattr(
        eventfabric.EventPublisher, "_init_cloud_sinks", lambda self: None
    )
    publisher = eventfabric.EventPublisher("korenet-prime")
    assert publisher.check_servicebus("cid") is False
    sink = types.SimpleNamespace(name="servicebus", publish=Mock())
    publisher._cloud_sinks = [sink]
    assert publisher.check_servicebus("cid") is True
    sink.publish.assert_called_once()
    sink.publish.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError):
        publisher.check_servicebus("cid")
