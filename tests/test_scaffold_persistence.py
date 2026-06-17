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
