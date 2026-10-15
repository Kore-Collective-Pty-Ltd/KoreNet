"""SQL persistence and fail-closed configuration tests for KoreOne Chip."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chip_store
from chip_domain import ChipProvisioned
from chip_store import ConcurrencyError, EventStore


class FakeDatabase:
    def __init__(self) -> None:
        self.events: list[tuple[str, int, str, str, str, object, str]] = []
        self.schema_exists = True
        self.fail_insert = False


class FakeCursor:
    def __init__(self, database: FakeDatabase) -> None:
        self.database = database
        self.rows: list[tuple] = []

    def execute(self, query: str, *parameters):
        if query.startswith("SELECT TOP (0) aggregate_id"):
            if not self.database.schema_exists:
                raise RuntimeError("chip_events schema migration missing")
            self.rows = []
        elif "SELECT TOP (1) version" in query:
            matches = [
                event for event in self.database.events if event[0] == parameters[0]
            ]
            self.rows = [(max(event[1] for event in matches),)] if matches else []
        elif query.startswith("INSERT INTO dbo.chip_events"):
            if self.database.fail_insert:
                raise RuntimeError("simulated SQL outage")
            self.database.events.append(tuple(parameters))
            self.rows = []
        elif "SELECT envelope FROM dbo.chip_events" in query:
            self.rows = [
                (event[6],)
                for event in sorted(self.database.events, key=lambda value: value[1])
                if event[0] == parameters[0]
            ]
        elif "SELECT DISTINCT aggregate_id" in query:
            self.rows = sorted({(event[0],) for event in self.database.events})
        else:
            raise AssertionError(f"Unexpected SQL in test double: {query}")
        return self

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, database: FakeDatabase) -> None:
        self.database = database
        self._cursor = FakeCursor(database)
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        return None

    def close(self):
        self.closed = True


def _configure_sql(monkeypatch, database: FakeDatabase) -> list[FakeConnection]:
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=tcp:unit-test.database.windows.net,1433;Database=chip_test",
    )
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORECHIP_REQUIRE_PERSISTENCE", raising=False)
    connections: list[FakeConnection] = []

    def connect(_dsn: str, timeout: int = 10) -> FakeConnection:
        connection = FakeConnection(database)
        connections.append(connection)
        return connection

    monkeypatch.setattr(chip_store, "_connect", connect)
    return connections


def test_sql_store_persists_and_rehydrates_across_instances(monkeypatch) -> None:
    database = FakeDatabase()
    connections = _configure_sql(monkeypatch, database)
    first = EventStore()
    event = ChipProvisioned(
        aggregate_id="CHIP-0000000000000001",
        correlation_id="corr-123",
        eid="89049032000012345678901234567890",
        kore_id="KORE-ID-ABC123DEF456",
    )

    first.append(event.aggregate_id, 0, [event])
    second = EventStore()

    loaded = second.load(event.aggregate_id)
    assert len(loaded) == 1
    assert loaded[0].event_id == event.event_id
    assert loaded[0].event_type == event.event_type
    assert loaded[0].correlation_id == event.correlation_id
    assert loaded[0].eid == event.eid
    assert second.all_ids() == [event.aggregate_id]
    assert all(connection.closed for connection in connections)


def test_sql_store_rejects_stale_version_without_inserting(monkeypatch) -> None:
    database = FakeDatabase()
    _configure_sql(monkeypatch, database)
    store = EventStore()
    event = ChipProvisioned(
        aggregate_id="CHIP-0000000000000002",
        correlation_id="corr-456",
    )
    store.append(event.aggregate_id, 0, [event])

    with pytest.raises(ConcurrencyError):
        store.append(event.aggregate_id, 0, [event])
    assert len(database.events) == 1


def test_configured_sql_failure_does_not_fall_back_to_memory(monkeypatch) -> None:
    database = FakeDatabase()
    _configure_sql(monkeypatch, database)
    store = EventStore()
    database.fail_insert = True
    event = ChipProvisioned(
        aggregate_id="CHIP-0000000000000003",
        correlation_id="corr-sql-outage",
    )

    with pytest.raises(RuntimeError, match="SQL append failed"):
        store.append(event.aggregate_id, 0, [event])
    assert store.backend == "sqlserver"
    assert store.load(event.aggregate_id) == []
    assert database.events == []


def test_required_persistence_rejects_missing_connection_string(monkeypatch) -> None:
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("KORECHIP_REQUIRE_PERSISTENCE", "true")

    with pytest.raises(RuntimeError, match="no SQL connection string"):
        EventStore()


def test_sql_store_fails_closed_when_schema_is_missing(monkeypatch) -> None:
    database = FakeDatabase()
    database.schema_exists = False
    _configure_sql(monkeypatch, database)

    with pytest.raises(RuntimeError, match="initialization failed"):
        EventStore()


@pytest.mark.parametrize(
    "dsn",
    [
        "Server=sql.example;Database=chip;Encrypt=no",
        "Server=sql.example;Database=chip;TrustServerCertificate=yes",
        "Server=sql.example;Database=chip;UID=operator",
        "Server=sql.example;Database=chip;Trusted_Connection=yes",
        "Server=sql.example;Encrypt=yes",
        "Database=chip;Encrypt=yes",
        "Server=sql.example;Database=chip;Driver={ODBC Driver 17 for SQL Server}",
    ],
)
def test_sql_dsn_rejects_unsafe_or_incomplete_configuration(dsn: str) -> None:
    with pytest.raises(ValueError):
        chip_store.normalize_dsn(dsn)


def test_sql_dsn_enforces_driver_encryption_and_certificate_validation() -> None:
    dsn = chip_store.normalize_dsn(
        "Server=tcp:sql.example,1433;Database=chip;Encrypt=yes"
    )
    assert "Driver={ODBC Driver 18 for SQL Server}" in dsn
    assert "Encrypt=yes" in dsn
    assert "TrustServerCertificate=no" in dsn
