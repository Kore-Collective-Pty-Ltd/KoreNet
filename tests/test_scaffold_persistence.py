"""Tests for PostgreSQL-backed scaffold persistence (dev volatile fallback)."""

from __future__ import annotations

import pytest
from dataclasses import dataclass, field

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)


@dataclass
class SampleItem:
    item_id: str = "item-1"
    name: str = "alpha"
    status: str = "ACTIVE"

    def to_dict(self):
        return {"item_id": self.item_id, "name": self.name, "status": self.status}


@dataclass
class SampleRecord:
    record_id: str = "rec-1"
    value: float = 1.0

    def to_dict(self):
        return {"record_id": self.record_id, "value": self.value}


@pytest.fixture(autouse=True)
def _dev_volatile(monkeypatch):
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)


def test_scaffold_persisted_dict_roundtrip():
    store = ScaffoldPersistedDict("test_scaffold_dict", SampleItem, id_field="item_id")
    store["item-1"] = SampleItem(item_id="item-1", name="beta")
    assert store.get("item-1") is not None
    assert store.get("item-1").name == "beta"
    assert store.get("missing", SampleItem(name="fallback")).name == "fallback"


def test_scaffold_persisted_records_append_and_get():
    records = ScaffoldPersistedRecords("test_scaffold_records", SampleRecord, id_field="record_id")
    rec = SampleRecord(record_id="rec-99", value=42.0)
    records.append(rec)
    found = records.get_by_id("rec-99")
    assert found is not None
    assert found.value == 42.0
    assert len(records.list_all()) == 1


def test_scaffold_records_length_tracks_replacement_and_removal():
    records = ScaffoldPersistedRecords("test_scaffold_record_length", SampleRecord)
    assert len(records) == 0
    records.append(SampleRecord(record_id="first"))
    records.append(SampleRecord(record_id="second"))
    assert len(records) == 2
    replacement = SampleRecord(record_id="first", value=3.0)
    records.append(replacement)
    assert len(records) == 2
    records.remove(replacement)
    assert len(records) == 1
    assert len(records) == len(records.list_all())


def test_ensure_schema_acquires_advisory_lock_before_ddl(monkeypatch):
    """Schema init must take a transaction-scoped advisory lock BEFORE any DDL.

    This serializes CREATE/ALTER across all pods/replicas and removes the
    concurrent-DDL AccessExclusiveLock deadlock that wedged FastAPI startup.
    No live database is required: a fake connection records executed SQL.
    """
    import contextlib

    import korenet_infrastructure.persistence.pg_database as pgdb
    import korenet_infrastructure.services.scaffold_persistence as sp

    executed: list[tuple[str, object]] = []

    class _FakeCursor:
        def execute(self, sql, params=None):
            executed.append((sql, params))

        def close(self):
            pass

    class _FakeConn:
        def cursor(self):
            return _FakeCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    class _FakeDB:
        is_pg = True

        def __init__(self, *args, **kwargs):
            pass

        @contextlib.contextmanager
        def _connect(self):
            yield _FakeConn()

    monkeypatch.setattr(pgdb, "KoreNetPGDatabase", _FakeDB)
    monkeypatch.setattr(pgdb, "DB_CRM", "korenet_crm", raising=False)
    # Force a fresh schema-init pass (module global is a process-wide gate).
    monkeypatch.setattr(sp, "_schema_ready", False, raising=False)

    # Constructing a ScaffoldStore triggers _ensure_schema() in __init__.
    sp.ScaffoldStore("advisory_lock_test_service")

    assert executed, "expected schema-init SQL to be executed against the DB"

    lowered = [sql.lower() for sql, _ in executed]
    lock_idx = next(
        (i for i, s in enumerate(lowered) if "pg_advisory_xact_lock" in s), None
    )
    ddl_idx = next((i for i, s in enumerate(lowered) if "create table" in s), None)

    assert lock_idx is not None, "advisory lock was never acquired"
    assert ddl_idx is not None, "schema DDL was never executed"
    assert lock_idx < ddl_idx, "advisory lock must be acquired BEFORE schema DDL"
    # The lock is the very first statement in the transaction.
    assert lock_idx == 0, "advisory lock must be the first statement in the transaction"
    # The lock key is passed as a bound parameter (no SQL injection surface).
    assert executed[lock_idx][1] == (sp._SCHEMA_ADVISORY_LOCK_KEY,)
    assert sp._schema_ready is True
