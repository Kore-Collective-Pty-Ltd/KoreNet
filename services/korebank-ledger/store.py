"""PostgreSQL-authoritative event streams with explicit in-memory test storage."""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

from domain import (DomainEvent, LedgerError, AccountOpened, JournalPosted, AccountFrozen,
                    PaymentDrafted, PaymentValidated, PaymentProposed, PaymentRejected)

_log = logging.getLogger("korebank-ledger")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "korebank-ledger"
T = TypeVar("T")


class ConcurrencyError(LedgerError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self, *, memory: bool = False) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._pg_dsn = os.getenv("KORENET_PG_CONNECTION_STRING", "").strip() or None
        self._pg_ready = False
        if not self._pg_dsn and not memory:
            raise RuntimeError("PostgreSQL configuration is required; memory mode is test-only and explicit")
        if self._pg_dsn:
            self._init_pg()

    def _init_pg(self) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS banking_events (
                           aggregate_id TEXT NOT NULL, version INTEGER NOT NULL,
                           event_id TEXT NOT NULL, event_type TEXT NOT NULL,
                           correlation_id TEXT NOT NULL, occurred_at TIMESTAMPTZ NOT NULL,
                           envelope JSONB NOT NULL,
                           PRIMARY KEY (aggregate_id, version))""")
                conn.commit()
            self._pg_ready = True
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_INIT_FAILED", "PostgreSQL initialization failed", correlation_id="startup")
            raise RuntimeError("PostgreSQL initialization failed; no memory fallback") from exc

    def append(self, aggregate_id: str, expected_version: int,
               events: List[DomainEvent]) -> None:
        if not events:
            return
        if any(event.aggregate_id != aggregate_id for event in events):
            raise LedgerError("Event aggregate does not match append target")
        if expected_version < 0:
            raise LedgerError("Expected version cannot be negative")
        if self._pg_ready:
            self._persist_pg(aggregate_id, expected_version, events)
            return
        with self._lock:
            stream = self._streams.setdefault(aggregate_id, [])
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}")
            stream.extend(events)

    def assert_ready(self) -> None:
        if self._pg_dsn:
            import psycopg
            with psycopg.connect(self._pg_dsn) as conn:
                conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SELECT aggregate_id, version FROM banking_events LIMIT 0")

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        if self._pg_ready:
            import psycopg
            try:
                with psycopg.connect(self._pg_dsn) as conn:
                    conn.execute("SET TRANSACTION READ ONLY")
                    rows = conn.execute(
                        "SELECT version, envelope FROM banking_events WHERE aggregate_id=%s ORDER BY version",
                        (aggregate_id,)).fetchall()
                events = []
                for expected, (version, envelope) in enumerate(rows, start=1):
                    if version != expected:
                        raise LedgerError("Persisted event stream version gap")
                    event = decode_event(envelope)
                    if event.aggregate_id != aggregate_id:
                        raise LedgerError("Persisted event aggregate mismatch")
                    events.append(event)
                return events
            except Exception as exc:
                emit_error("infrastructure", "PG_READ_FAILED", "Persisted event read failed", correlation_id=aggregate_id)
                raise RuntimeError("Persisted event read failed; no memory fallback") from exc
        with self._lock:
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        if self._pg_ready:
            import psycopg
            try:
                with psycopg.connect(self._pg_dsn) as conn:
                    conn.execute("SET TRANSACTION READ ONLY")
                    return [row[0] for row in conn.execute(
                        "SELECT DISTINCT aggregate_id FROM banking_events ORDER BY aggregate_id").fetchall()]
            except Exception as exc:
                emit_error("infrastructure", "PG_READ_FAILED", "Aggregate inventory failed", correlation_id="inventory")
                raise RuntimeError("Aggregate inventory failed") from exc
        with self._lock:
            return list(self._streams.keys())

    def _persist_pg(self, aggregate_id: str, base_version: int,
                    events: List[DomainEvent]) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 7140778))", (aggregate_id,))
                current = conn.execute("SELECT COALESCE(MAX(version),0) FROM banking_events WHERE aggregate_id=%s",
                                       (aggregate_id,)).fetchone()[0]
                if current != base_version:
                    raise ConcurrencyError("Persisted aggregate version changed")
                event_ids = [evt.event_id for evt in events]
                if len(set(event_ids)) != len(event_ids):
                    raise LedgerError("Duplicate event IDs in append")
                if conn.execute("SELECT 1 FROM banking_events WHERE aggregate_id=%s AND event_id=ANY(%s) LIMIT 1",
                                (aggregate_id, event_ids)).fetchone():
                    raise ConcurrencyError("Event already persisted; reconcile original result")
                for i, evt in enumerate(events):
                    conn.execute(
                        """INSERT INTO banking_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (aggregate_id, base_version + i + 1, evt.event_id, evt.event_type,
                         evt.correlation_id, evt.occurred_at, json.dumps(evt.envelope())))
                conn.commit()
        except ConcurrencyError:
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_APPEND_FAILED", "PostgreSQL append outcome unknown",
                       correlation_id=events[0].correlation_id)
            raise RuntimeError("PostgreSQL append outcome unknown; reconcile event IDs before retry") from exc


def decode_event(envelope: Dict) -> DomainEvent:
    if not isinstance(envelope, dict) or envelope.get("source") != SERVICE:
        raise LedgerError("Invalid persisted event envelope")
    event_classes = (AccountOpened, JournalPosted, AccountFrozen, PaymentDrafted,
                     PaymentValidated, PaymentProposed, PaymentRejected)
    event_class = next((candidate for candidate in event_classes
                        if candidate(aggregate_id="", correlation_id="").event_type == envelope.get("eventType")), None)
    if event_class is None:
        raise LedgerError("Unknown persisted event type")
    payload = envelope.get("payload")
    if not isinstance(payload, dict) or set(payload) & {"aggregate_id", "correlation_id", "event_id", "occurred_at"}:
        raise LedgerError("Invalid persisted event payload")
    return event_class(aggregate_id=envelope["aggregateId"], correlation_id=envelope["correlationId"],
                       event_id=envelope["eventId"], occurred_at=datetime.fromisoformat(envelope["occurredAt"]), **payload)


class Repository:
    """Loads/rehydrates any aggregate via a supplied rehydrate function."""

    def __init__(self, store: EventStore, publisher: "EventPublisher",
                 rehydrate: Callable[[str, List[DomainEvent]], T]) -> None:
        self._store = store
        self._publisher = publisher
        self._rehydrate = rehydrate

    def load(self, aggregate_id: str) -> Optional[T]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return self._rehydrate(aggregate_id, events)

    def save_new(self, aggregate_id: str, events: List[DomainEvent]) -> None:
        self._store.append(aggregate_id, 0, events)
        for e in events:
            self._publisher.publish(e)

    def append(self, aggregate_id: str, new_events: List[DomainEvent],
               expected_version: int) -> None:
        self._store.append(aggregate_id, expected_version, new_events)
        for e in new_events:
            self._publisher.publish(e)

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [e.envelope() for e in self._store.load(aggregate_id)]


class EventPublisher:
    def __init__(self, *, local: bool = False) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv("KOREBANK_EVENT_TOPIC", "korenet-payment-events").strip()
        self._sender = None
        if not self._sb_fqdn and not local:
            raise RuntimeError("Service Bus namespace is required for event publication")
        if self._sb_fqdn:
            self._init_bus()

    def _init_bus(self) -> None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._sender = client.get_topic_sender(topic_name=self._topic)
        except Exception as exc:
            emit_error("infrastructure", "BUS_INIT_FAILED", "Service Bus initialization failed", correlation_id="startup")
            raise RuntimeError("Service Bus initialization failed") from exc

    def publish(self, event: DomainEvent) -> None:
        env = event.envelope()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(ServiceBusMessage(
                    json.dumps(env), content_type="application/json",
                    correlation_id=event.correlation_id, message_id=event.event_id))
            except Exception as exc:  # pragma: no cover - infra dependent
                emit_error("infrastructure", "BUS_PUBLISH_FAILED", "Persisted event delivery failed",
                           correlation_id=event.correlation_id)
                raise RuntimeError("Persisted event delivery failed; reconcile before retry") from exc


_ERROR_TOPICS = {
    "payment": "korenet-payment-errors", "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors", "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}


def emit_error(category: str, code: str, message: str, *, correlation_id: str,
               severity: str = "HIGH") -> None:
    _log.error(json.dumps({"korenet_error": {
        "correlationId": correlation_id, "severity": severity,
        "topic": _ERROR_TOPICS.get(category, "korenet-infrastructure-errors"),
        "source": SERVICE, "timestamp": datetime.now(timezone.utc).isoformat(),
        "error": {"code": code, "message": message, "category": category}}}))
