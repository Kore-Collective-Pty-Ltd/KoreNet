"""Durable KoreTradeX event-store contract tests."""

from __future__ import annotations

import sys
from datetime import date
from types import SimpleNamespace

import pytest

from domain import LetterOfCredit
from money import Money
from store import ConcurrencyError, EventPublisher, EventStore, event_from_envelope


class FakeResult:
    def __init__(self, rows=None, row=None) -> None:
        self._rows = rows or []
        self._row = row

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._row


class FakeDatabase:
    def __init__(self) -> None:
        self.events: list[tuple] = []

    def connect(self, _dsn: str):
        return FakeConnection(self)


class FakeConnection:
    def __init__(self, database: FakeDatabase) -> None:
        self.database = database

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def commit(self) -> None:
        return None

    def execute(self, query: str, parameters=()):
        normalized = " ".join(query.split()).lower()
        if normalized.startswith("create table") or "pg_advisory_xact_lock" in normalized:
            return FakeResult()
        if normalized.startswith("select coalesce(max(version)"):
            aggregate_id = parameters[0]
            versions = [row[1] for row in self.database.events if row[0] == aggregate_id]
            return FakeResult(row=(max(versions) if versions else 0,))
        if normalized.startswith("insert into trade_events"):
            self.database.events.append(tuple(parameters))
            return FakeResult()
        if normalized.startswith("select envelope from trade_events"):
            aggregate_id = parameters[0]
            rows = sorted(
                ((row[1], row[6]) for row in self.database.events if row[0] == aggregate_id),
                key=lambda item: item[0],
            )
            return FakeResult(rows=[(envelope,) for _, envelope in rows])
        if normalized.startswith("select distinct aggregate_id"):
            return FakeResult(rows=[(value,) for value in sorted({row[0] for row in self.database.events})])
        raise AssertionError(f"unexpected SQL: {normalized}")


def draft_credit():
    return LetterOfCredit.draft(
        applicant="Importer",
        beneficiary="Exporter",
        issuing_bank="KoreBank",
        amount=Money.of("1000.00", "USD"),
        expiry_date=date(2026, 12, 31),
        latest_shipment_date=date(2026, 12, 1),
        required_documents=["Commercial Invoice"],
        correlation_id="store-test",
    )


def test_event_envelope_round_trip_preserves_domain_type():
    _, event = draft_credit()
    restored = event_from_envelope(event.envelope())
    assert type(restored) is type(event)
    assert restored == event


def test_postgres_is_authoritative_across_store_instances(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=database.connect))
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://unit-test")
    monkeypatch.setenv("KORETRADEX_REQUIRE_PERSISTENCE", "true")

    writer = EventStore()
    credit, drafted = draft_credit()
    writer.append(credit.aggregate_id, 0, [drafted])

    reader = EventStore()
    restored = reader.load(credit.aggregate_id)
    assert restored == [drafted]
    assert reader.all_ids() == [credit.aggregate_id]
    assert reader.durable is True

    with pytest.raises(ConcurrencyError):
        writer.append(credit.aggregate_id, 0, [drafted])


def test_required_eventbus_fails_closed_without_namespace(monkeypatch):
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.setenv("KORETRADEX_REQUIRE_EVENTBUS", "true")
    with pytest.raises(RuntimeError, match="EventBus is required"):
        EventPublisher()