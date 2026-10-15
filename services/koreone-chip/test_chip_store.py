"""Offline SQL store contract checks; no database is contacted."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chip_domain import Chip, ChipError
from chip_store import ConcurrencyError, EventStore, _decode_event, normalize_dsn


def test_event_roundtrip_preserves_identity_and_time():
    chip, event = Chip.provision(
        eid="8" * 32, kore_id="KORE-ID-ABC123DEF456", correlation_id="corr"
    )
    restored = _decode_event(json.dumps(event.envelope()))
    assert restored == event
    assert (
        Chip.rehydrate(chip.aggregate_id, [restored]).aggregate_id == chip.aggregate_id
    )


def test_memory_identity_mismatch_and_stale_version(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    store = EventStore()
    chip, event = Chip.provision(
        eid="8" * 32, kore_id="KORE-ID-ABC123DEF456", correlation_id="corr"
    )
    with pytest.raises(ChipError):
        store.append("OTHER", 0, [event])
    store.append(chip.aggregate_id, 0, [event])
    with pytest.raises(ConcurrencyError):
        store.append(chip.aggregate_id, 0, [event])


def test_required_persistence_fails_closed_without_sql(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("KORECHIP_REQUIRE_PERSISTENCE", "true")
    with pytest.raises(ChipError, match="persistence is required"):
        EventStore()


def test_legacy_postgres_requires_explicit_sql_port(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://offline/fixture")
    with pytest.raises(ChipError, match="explicit SQL Server port"):
        EventStore()


def test_sql_append_load_conflict_and_failure(monkeypatch):
    state = {"version": 0, "rows": [], "commits": 0, "closed": 0, "fail": False}
    calls = []

    class Cursor:
        def execute(self, sql, params=()):
            calls.append((sql, params))
            self.sql = sql
            if sql.startswith("INSERT"):
                if state["fail"]:
                    raise RuntimeError("write failed")
                state["pending"] = (params[1], params[6])
            return self

        def fetchone(self):
            return (state["version"],)

        def fetchall(self):
            return state["rows"]

        def close(self):
            pass

    class Connection:
        def cursor(self):
            return Cursor()

        def commit(self):
            state["commits"] += 1
            state["rows"].append(state.pop("pending"))
            state["version"] += 1

        def rollback(self):
            state.pop("pending", None)

        def close(self):
            state["closed"] += 1

    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=lambda *args, **kwargs: Connection()),
    )
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Server=offline;Database=fixture"
    )
    store = EventStore()
    chip, event = Chip.provision(
        eid="8" * 32, kore_id="KORE-ID-ABC123DEF456", correlation_id="corr"
    )
    store.append(chip.aggregate_id, 0, [event])
    assert EventStore().load(chip.aggregate_id) == [event]
    with pytest.raises(ConcurrencyError):
        store.append(chip.aggregate_id, 0, [event])
    state["fail"] = True
    with pytest.raises(ChipError):
        store.append(chip.aggregate_id, 1, [event])
    assert state["commits"] == 1
    assert store._streams == {}
    assert state["closed"] == 6
    assert any("UPDLOCK, HOLDLOCK" in sql for sql, params in calls)
    insert = next(params for sql, params in calls if sql.startswith("INSERT"))
    assert insert[0] == chip.aggregate_id
    assert insert[2] == event.event_id
    assert insert[5] == event.occurred_at.isoformat()


def test_sql_connection_contract():
    assert "pwd={semi;brace}}value}" in normalize_dsn(
        "Server=offline;Initial Catalog=fixture;Password={semi;brace}}value}"
    )
    for value in (
        "postgresql://offline/fixture",
        "Host=offline;Database=fixture",
        "Server=offline",
        "Server=offline;Database=fixture;Encrypt=no",
        "Server=offline;Database=fixture;TrustServerCertificate=yes",
        "Server=offline;Database=fixture;Server=other",
    ):
        with pytest.raises(ValueError):
            normalize_dsn(value)
