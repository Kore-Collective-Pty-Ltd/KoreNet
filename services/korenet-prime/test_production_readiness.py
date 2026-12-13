"""Production dependency failures must never masquerade as a healthy service."""

import json
import types
from unittest.mock import Mock

import app as api
import eventfabric
import memory
import pytest
import registry
import runtime
import trust
from fastapi.testclient import TestClient

import db


@pytest.fixture(autouse=True)
def isolate_requirements(monkeypatch):
    for name in (
        "KORENET_PRIME_REQUIRE_PRODUCTION_READINESS",
        "KORENET_MEMORY_REQUIRE_DURABLE",
        "KORENET_MEMORY_BACKEND_MODE",
        "KORENET_TRUST_REQUIRE_CONFIGURED",
        "KORENET_SIGNING_KEY_DERIVATION",
        "REDIS_URL",
        "MEMORY_MCP_URL",
        "KORENET_SQL_EXPECTED_DATABASE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(db, "_SQL_CONN", "")


def test_required_durable_scopes_and_registry_never_accept_volatile_writes(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    fabric = memory.MemoryFabric()
    directory = registry.AgentRegistry()
    assert fabric.backends()["agent"] == "Unavailable"
    assert directory.backend() == "Unavailable"
    for scope in ("agent", "org"):
        with pytest.raises(RuntimeError, match="durable"):
            fabric.put(scope, "key", "value", None, {})
        assert fabric._inmem.get(scope, "key") is None
    with pytest.raises(RuntimeError, match="(?i)durable"):
        directory.register("agent", "Agent", [], 1)
    assert directory._mem == {}
    fabric.put("session", "key", "value", None, {})
    assert fabric.get("session", "key") == "value"


def test_invalid_required_flag_cannot_silently_disable_durability(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "tru")
    with pytest.raises(ValueError, match="Invalid boolean"):
        runtime.durable_required()


def test_sql_mode_never_contacts_or_substitutes_memory_mcp(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_BACKEND_MODE", "sqlserver")
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    monkeypatch.setenv("MEMORY_MCP_URL", "https://unused.invalid/mcp")
    opener = Mock(
        side_effect=AssertionError("MCP must not be contacted in SQL-only mode")
    )
    monkeypatch.setattr(memory.urllib.request, "urlopen", opener)
    fabric = memory.MemoryFabric()
    assert fabric.backends()["org"] == "Unavailable"
    opener.assert_not_called()


def test_workload_identity_reuses_credential_and_packs_token(monkeypatch):
    import struct
    import azure.identity

    credential = Mock()
    credential.get_token.return_value = types.SimpleNamespace(token="test-token")
    factory = Mock(return_value=credential)
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "projected-token")
    monkeypatch.setattr(db, "_credential", None)
    monkeypatch.setattr(azure.identity, "WorkloadIdentityCredential", factory)
    encoded = "test-token".encode("utf-16-le")
    expected = struct.pack("<i", len(encoded)) + encoded
    assert db._workload_identity_token() == expected
    assert db._workload_identity_token() == expected
    factory.assert_called_once_with()
    assert credential.get_token.call_count == 2
    credential.get_token.assert_called_with("https://database.windows.net/.default")


def test_workload_identity_connect_strips_conflicting_auth(monkeypatch):
    driver = types.SimpleNamespace(connect=Mock())
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", driver)
    monkeypatch.setattr(db, "_workload_identity_token", Mock(return_value=b"packed"))
    db._connect("Driver={ODBC Driver 18 for SQL Server};Server=approved;Database=approved;"
                "Authentication=ActiveDirectoryServicePrincipal; UID=old;PWD=old;"
                "User ID=old;Password=old;Encrypt=yes;")
    driver.connect.assert_called_once_with(
        "Driver={ODBC Driver 18 for SQL Server};Server=approved;Database=approved;Encrypt=yes",
        autocommit=True,
        timeout=db._CONNECT_TIMEOUT,
        attrs_before={1256: b"packed"},
    )


def test_workload_identity_failure_never_falls_back_to_dsn_auth(monkeypatch):
    driver = types.SimpleNamespace(connect=Mock())
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", driver)
    monkeypatch.setattr(db, "_workload_identity_token", Mock(side_effect=RuntimeError("unavailable")))
    with pytest.raises(RuntimeError, match="unavailable"):
        db._connect("Authentication=ActiveDirectoryServicePrincipal;UID=old;PWD=old")
    driver.connect.assert_not_called()


def test_sql_failure_reports_only_safe_state_never_driver_message(monkeypatch):
    class DriverError(Exception):
        pass

    driver = types.SimpleNamespace(
        Error=DriverError,
        connect=Mock(side_effect=DriverError("28000", "SECRET_SENTINEL")),
    )
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", driver)
    with pytest.raises(db.SqlConnectionError) as caught:
        with db._Pool("SECRET_DSN").connection():
            pytest.fail("Failed SQL must never yield a connection")
    assert caught.value.sqlstate == "28000"
    assert "SECRET" not in str(caught.value)
    driver.connect.assert_called_once_with("SECRET_DSN", autocommit=True, timeout=db._CONNECT_TIMEOUT)
    for args in [(), ("SECRET_DSN",), (None,), ("28000\nSECRET",)]:
        error = db.SqlConnectionError(DriverError(*args))
        assert error.sqlstate == "UNAVAILABLE"
        assert "SECRET" not in str(error)


@pytest.mark.parametrize("expected,actual", [("", "other"), ("approved", "other")])
def test_required_database_name_guard_precedes_schema_and_closes_connection(
    monkeypatch, expected, actual
):
    class DriverError(Exception):
        pass

    connection = Mock()
    connection.execute.return_value.fetchone.return_value = (actual,)
    driver = types.SimpleNamespace(
        Error=DriverError, connect=Mock(return_value=connection)
    )
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", driver)
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    monkeypatch.setenv("KORENET_SQL_EXPECTED_DATABASE", expected)
    with pytest.raises(RuntimeError, match="(required|approved target)"):
        with db._Pool("offline").connection():
            pytest.fail("Wrong database must not be yielded")
    connection.close.assert_called_once()
    if expected:
        connection.execute.assert_called_once_with("SELECT DB_NAME()")
    else:
        connection.execute.assert_not_called()


def test_production_trust_rejects_missing_and_cached_ephemeral_keys(monkeypatch):
    monkeypatch.setenv("KORENET_TRUST_REQUIRE_CONFIGURED", "true")
    monkeypatch.delenv("KORENET_SIGNING_KEY", raising=False)
    monkeypatch.setattr(trust, "_engine", None)
    with pytest.raises(trust.TrustError, match="required"):
        trust.get_engine()
    monkeypatch.setattr(trust, "_engine", Mock())
    monkeypatch.setattr(trust, "_ephemeral", True)
    with pytest.raises(trust.TrustError, match="Cached ephemeral"):
        trust.get_engine()


def test_established_lick_domain_derivation_is_stable_and_separated(monkeypatch):
    import hashlib
    import hmac

    monkeypatch.setenv("KORENET_TRUST_REQUIRE_CONFIGURED", "true")
    monkeypatch.setenv("KORENET_SIGNING_KEY_DERIVATION", "lick-domain-v1")
    monkeypatch.setenv("KORENET_LICK_KEY", "offline-test-master-" + "x" * 32)
    monkeypatch.delenv("KORENET_SIGNING_KEY", raising=False)
    monkeypatch.setattr(trust, "_engine", None)
    monkeypatch.setattr(trust, "_ephemeral", False)
    engine, ephemeral = trust.get_engine()
    master = trust.os.environ["KORENET_LICK_KEY"].encode()
    assert ephemeral is False
    assert (
        engine._sk
        == hmac.new(master, b"korenet-prime:koreid-signing:v1", hashlib.sha256).digest()
    )
    assert engine._sk != engine._lk
    token = engine.mint_koreid("offline-agent", 1, ["read"])
    monkeypatch.setattr(trust, "_engine", None)
    second, ephemeral = trust.get_engine()
    assert ephemeral is False
    assert second.verify_koreid(token)["sub"] == "offline-agent"


@pytest.mark.parametrize(
    "mode,key", [("unknown", "x" * 32), ("lick-domain-v1", "short")]
)
def test_invalid_or_weak_derivation_never_falls_back(monkeypatch, mode, key):
    monkeypatch.setenv("KORENET_SIGNING_KEY_DERIVATION", mode)
    monkeypatch.setenv("KORENET_LICK_KEY", key)
    monkeypatch.setattr(trust, "_engine", None)
    with pytest.raises(trust.TrustError, match="derivation"):
        trust.get_engine()


def test_readiness_requires_real_servicebus_ack_not_just_a_configured_sink(monkeypatch):
    for name in ("SERVICE_BUS_NAMESPACE_FQDN", "EVENT_HUB_FQDN", "EVENT_GRID_ENDPOINT"):
        monkeypatch.delenv(name, raising=False)
    publisher = eventfabric.EventPublisher("korenet-prime")
    clock = Mock(return_value=0.0)
    monkeypatch.setattr(eventfabric.time, "monotonic", clock)
    assert publisher.servicebus_ready("cid") is False
    sink = types.SimpleNamespace(
        name="servicebus", publish=Mock(side_effect=RuntimeError("SECRET"))
    )
    publisher._cloud_sinks = [sink]
    assert publisher.servicebus_ready("cid") is False
    sink.publish.side_effect = None
    assert publisher.servicebus_ready("cid") is True
    assert sink.publish.call_count == 2
    assert publisher.servicebus_ready("cid") is True
    assert sink.publish.call_count == 2
    clock.return_value = 31.0
    sink.publish.side_effect = RuntimeError("SECRET")
    assert publisher.servicebus_ready("cid") is False


def test_servicebus_failure_is_redacted_and_errors_use_mapped_topic(
    monkeypatch, caplog
):
    import logging
    import sys

    monkeypatch.setitem(
        sys.modules,
        "azure.servicebus",
        types.SimpleNamespace(
            ServiceBusMessage=lambda payload, **kwargs: {
                "payload": json.loads(payload),
                **kwargs,
            },
        ),
    )
    sink = eventfabric._ServiceBusSink.__new__(eventfabric._ServiceBusSink)
    sink._topic = "korenet-audit-events"
    sink._client = Mock()
    sink._senders = {sink._topic: Mock()}
    envelope = eventfabric.build_envelope(
        "error", "test-cid", "korenet-prime", {"topic": "korenet-vault-errors"}, "HIGH"
    )
    sink.publish(envelope, {})
    sink._client.get_topic_sender.assert_called_once_with(
        topic_name="korenet-vault-errors", socket_timeout=5
    )
    sink._client.get_topic_sender.return_value.send_messages.assert_called_once()
    sink._senders["korenet-vault-errors"].send_messages.side_effect = RuntimeError(
        "SECRET"
    )
    publisher = eventfabric.EventPublisher("korenet-prime")
    publisher._cloud_sinks = [sink]
    with caplog.at_level(logging.WARNING):
        publisher.emit("error", "test-cid", {"topic": "korenet-vault-errors"}, "HIGH")
    assert "SECRET" not in caplog.text
    assert "RuntimeError" in caplog.text


def healthy_dependencies(monkeypatch):
    monkeypatch.setattr(api.db, "readiness", Mock(return_value=True))
    monkeypatch.setattr(
        api._memory,
        "backends",
        lambda: {
            "session": "InMemoryBackend",
            "agent": "SqlBackend",
            "org": "SqlBackend",
        },
    )
    monkeypatch.setattr(api._registry, "backend", lambda: "SqlServerBackend")
    monkeypatch.setattr(api._registry, "count", lambda: 0)
    monkeypatch.setattr(api, "_trust", Mock())
    monkeypatch.setattr(api, "_trust_ephemeral", False)
    monkeypatch.setattr(api._publisher, "servicebus_ready", Mock(return_value=True))


def test_readiness_success_shape_and_liveness(monkeypatch):
    healthy_dependencies(monkeypatch)
    client = TestClient(api.app)
    response = client.get("/readyz", headers={"X-Correlation-ID": "test-cid"})
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True and all(body["checks"].values())
    assert body["service"] == "korenet-prime"
    assert body["correlationId"] == "test-cid"
    assert client.get("/livez").status_code == 200


@pytest.mark.parametrize("failure", ["sql", "memory", "registry", "trust", "audit"])
def test_each_failed_production_dependency_blocks_api_and_readiness(
    monkeypatch, failure
):
    monkeypatch.setenv("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS", "true")
    healthy_dependencies(monkeypatch)
    if failure == "sql":
        monkeypatch.setattr(
            api.db, "readiness", Mock(side_effect=RuntimeError("private"))
        )
    elif failure == "memory":
        monkeypatch.setattr(
            api._memory,
            "backends",
            lambda: {
                "session": "InMemoryBackend",
                "agent": "InMemoryBackend",
                "org": "InMemoryBackend",
            },
        )
    elif failure == "registry":
        monkeypatch.setattr(api._registry, "backend", lambda: "InMemoryBackend")
    elif failure == "trust":
        monkeypatch.setattr(api, "_trust_ephemeral", True)
    else:
        monkeypatch.setattr(
            api._publisher, "servicebus_ready", Mock(return_value=False)
        )
    client = TestClient(api.app)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert client.get("/api/v1/agents").status_code == 503
    health = client.get("/health").json()
    assert health["status"] == "degraded" and health["ready"] is False
    assert client.get("/livez").status_code == 200


def test_registry_startup_error_is_reported_without_raw_credentials(monkeypatch):
    monkeypatch.setattr(db, "is_configured", lambda: True)
    monkeypatch.setattr(db, "get_pool", Mock(side_effect=RuntimeError("SECRET")))
    reporter = Mock()
    monkeypatch.setattr(registry, "report_failure", reporter)
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    directory = registry.AgentRegistry()
    assert directory.backend() == "Unavailable"
    reporter.assert_called_once()


def test_sql_recovery_restores_required_backends_without_volatile_writes(monkeypatch):
    monkeypatch.setenv("KORENET_MEMORY_REQUIRE_DURABLE", "true")
    monkeypatch.setenv("KORENET_MEMORY_BACKEND_MODE", "sqlserver")
    monkeypatch.setattr(db, "is_configured", lambda: True)
    pool = Mock(side_effect=RuntimeError("offline"))
    monkeypatch.setattr(db, "get_pool", pool)
    fabric = memory.MemoryFabric()
    directory = registry.AgentRegistry()
    assert fabric.backends()["agent"] == "Unavailable"
    assert directory.backend() == "Unavailable"
    pool.side_effect = None
    pool.return_value = Mock()
    assert fabric.restore_required_sql() is True
    assert directory.restore_required_sql() is True
    assert fabric.backends()["agent"] == "SqlBackend"
    assert directory.backend() == "SqlServerBackend"
    assert fabric.restore_required_sql() is False
    assert directory.restore_required_sql() is False
    assert fabric._inmem.get("agent", "key") is None
    assert directory._mem == {}


def test_manifest_wires_distinct_liveness_and_readiness():
    from pathlib import Path

    import yaml

    deployment = next(
        yaml.safe_load_all(Path(__file__).with_name("k8s.yaml").read_text())
    )
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert container["livenessProbe"]["httpGet"]["path"] == "/livez"
    assert container["readinessProbe"]["httpGet"]["path"] == "/readyz"
    assert (
        next(
            e["value"]
            for e in container["env"]
            if e["name"] == "KORENET_PRIME_REQUIRE_PRODUCTION_READINESS"
        )
        == "true"
    )


def _sql_down_then_up(monkeypatch):
    import readiness

    monkeypatch.setenv("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS", "true")
    monkeypatch.setenv("KORENET_MEMORY_BACKEND_MODE", "sqlserver")
    monkeypatch.setenv("KORENET_PRIME_SQL_RECOVERY_INTERVAL_SECONDS", "0")
    monkeypatch.setattr(readiness, "_last_recovery_attempt", float("-inf"))
    monkeypatch.setattr(db, "is_configured", lambda: True)
    monkeypatch.setattr(db, "readiness", Mock(return_value=True))
    pool = Mock(side_effect=RuntimeError("offline"))
    monkeypatch.setattr(db, "get_pool", pool)
    publisher = Mock()
    publisher.servicebus_ready.return_value = True
    return readiness, pool, memory.MemoryFabric(), registry.AgentRegistry(), publisher


def test_readiness_recovers_startup_sql_outage_without_restart(monkeypatch):
    readiness, pool, fabric, directory, publisher = _sql_down_then_up(monkeypatch)
    checks = readiness.check_dependencies(fabric, directory, False, publisher, "cid")
    assert checks["durableMemory"] is False and checks["durableRegistry"] is False
    pool.side_effect = None
    pool.return_value = Mock()
    checks = readiness.check_dependencies(fabric, directory, False, publisher, "cid")
    assert all(checks.values())
    assert fabric.backends()["agent"] == "SqlBackend"
    assert directory.backend() == "SqlServerBackend"
    assert fabric._inmem.get("agent", "key") is None and directory._mem == {}


def test_sql_recovery_attempts_are_rate_limited(monkeypatch):
    readiness, pool, fabric, directory, publisher = _sql_down_then_up(monkeypatch)
    monkeypatch.setenv("KORENET_PRIME_SQL_RECOVERY_INTERVAL_SECONDS", "3600")
    attempts = pool.call_count
    for _ in range(3):
        readiness.check_dependencies(fabric, directory, False, publisher, "cid")
    assert pool.call_count == attempts + 2  # one attempt each for memory and registry
    assert directory.backend() == "Unavailable"


def test_registry_recovery_reseeds_fleet_before_readiness(monkeypatch):
    readiness, pool, fabric, directory, publisher = _sql_down_then_up(monkeypatch)
    seed = Mock()
    readiness.check_dependencies(fabric, directory, False, publisher, "cid", seed)
    seed.assert_not_called()
    pool.side_effect = None
    pool.return_value = Mock()
    checks = readiness.check_dependencies(
        fabric, directory, False, publisher, "cid", seed
    )
    assert all(checks.values())
    seed.assert_called_once_with("cid")


def test_pending_fleet_seed_runs_once_and_respects_disabled_seed(monkeypatch):
    seeder = Mock(return_value=3)
    monkeypatch.setattr(api, "seed_fleet", seeder)
    monkeypatch.setattr(api, "_fleet_seed_pending", True)
    api._seed_fleet_if_pending("cid")
    api._seed_fleet_if_pending("cid")
    seeder.assert_called_once()
    monkeypatch.setattr(api, "_fleet_seed_pending", False)
    api._seed_fleet_if_pending("cid")
    seeder.assert_called_once()


def test_failed_fleet_seed_stays_pending_for_retry(monkeypatch):
    seeder = Mock(side_effect=RuntimeError("private"))
    monkeypatch.setattr(api, "seed_fleet", seeder)
    monkeypatch.setattr(api, "_fleet_seed_pending", True)
    api._seed_fleet_if_pending("cid")
    assert api._fleet_seed_pending is True
    seeder.side_effect = None
    api._seed_fleet_if_pending("cid")
    assert api._fleet_seed_pending is False
