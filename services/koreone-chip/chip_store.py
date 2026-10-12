"""KoreOne chip event store, repository & event publishing.

Same substrate as korecard-issuing and the other sovereign-stack verticals:
in-memory by default; SQL Server ``dbo.chip_events`` when KORENET_SQL_CONNECTION_STRING
is present. Optimistic concurrency on version. Every event is published to Service
Bus (best-effort, default topic ``korenet-card-events`` so chip events fan into the
existing card event stream) and always logged as a canonical envelope on stdout
(NO_EVENT_NO_ACTION). Errors route to the mapped ``korenet-*-errors`` topics.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

from chip_domain import ChipError, DomainEvent
import chip_domain

_log = logging.getLogger("koreone-chip")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koreone-chip"
T = TypeVar("T")

def normalize_dsn(dsn: str) -> str:
    """Accept only SQL Server ODBC configuration, preserving braced values."""
    value = (dsn or "").strip()
    if not value or value.lower().startswith(("postgres://", "postgresql://")):
        raise ValueError("A SQL Server ODBC connection string is required")
    aliases = {"data source": "server", "initial catalog": "database",
               "user id": "uid", "username": "uid", "password": "pwd"}
    options = {}
    pattern = re.compile(r"\s*([^;=]+?)\s*=\s*(\{(?:[^}]|}})*\}|[^;{}]*)(?:;|$)")
    position = 0
    while position < len(value):
        match = pattern.match(value, position)
        if match is None:
            raise ValueError("Malformed SQL Server connection string")
        key = aliases.get(match[1].lower(), match[1].lower())
        if key in options or key in {"host", "port", "dbname", "sslmode", "ssl mode"}:
            raise ValueError("Duplicate or PostgreSQL connection option")
        options[key] = match[2].strip()
        position = match.end()
    for key, allowed, default in (
        ("driver", {"odbc driver 18 for sql server"}, "{ODBC Driver 18 for SQL Server}"),
        ("encrypt", {"yes", "true", "mandatory", "strict"}, "yes"),
        ("trustservercertificate", {"no", "false"}, "no"),
    ):
        option = options.get(key, default)
        if option.strip("{}").lower() not in allowed:
            raise ValueError("Unsafe SQL Server connection option")
        options[key] = {"true": "yes", "false": "no"}.get(option.strip("{}").lower(), option)
    if not options.get("server") or not options.get("database"):
        raise ValueError("Explicit SQL Server and database are required")
    return ";".join(f"{key}={option}" for key, option in options.items()) + ";"


class ConcurrencyError(ChipError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        raw = (os.getenv("KORENET_SQL_CONNECTION_STRING") or os.getenv("SQL_CONNECTION_STRING") or "").strip()
        if not raw and os.getenv("KORENET_PG_CONNECTION_STRING", "").strip():
            emit_error("infrastructure", "SQL_CONFIG_REQUIRED", "Legacy database configuration rejected",
                       correlation_id="startup")
            raise ChipError("Legacy PostgreSQL configuration must be replaced with SQL Server")
        try:
            self._sql_dsn = normalize_dsn(raw) if raw else None
        except ValueError as exc:
            emit_error("infrastructure", "SQL_CONFIG_INVALID", "SQL Server configuration rejected",
                       correlation_id="startup")
            raise ChipError("Invalid SQL Server chip configuration") from exc
        if self._sql_dsn:
            with self._connection("startup") as conn:
                cur = conn.cursor()
                try:
                    cur.execute("SELECT TOP (0) aggregate_id, version, event_id, envelope FROM dbo.chip_events")
                finally:
                    cur.close()

    @contextmanager
    def _connection(self, correlation_id: str):
        conn = None
        try:
            import pyodbc

            conn = pyodbc.connect(self._sql_dsn, autocommit=False, timeout=15)
            conn.timeout = 15
            yield conn
        except ConcurrencyError:
            raise
        except Exception as exc:
            emit_error("infrastructure", "SQL_STORE_FAILED", type(exc).__name__,
                       correlation_id=correlation_id)
            raise ChipError("SQL Server chip store unavailable") from exc
        finally:
            if conn is not None:
                try:
                    conn.rollback()
                finally:
                    conn.close()

    def append(self, aggregate_id: str, expected_version: int,
               events: List[DomainEvent]) -> None:
        if not events:
            return
        if any(event.aggregate_id != aggregate_id for event in events):
            raise ChipError("Event aggregate identity mismatch")
        with self._lock:
            if self._sql_dsn:
                self._persist_sql(aggregate_id, expected_version, events)
                return
            stream = self._streams.setdefault(aggregate_id, [])
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}")
            stream.extend(events)

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            if self._sql_dsn:
                with self._connection("chip-load") as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute("SELECT version, envelope FROM dbo.chip_events WHERE aggregate_id = ? ORDER BY version", (aggregate_id,))
                        rows = cur.fetchall()
                        events = []
                        for version, envelope in rows:
                            if version != len(events) + 1:
                                raise ChipError("Chip event version gap")
                            event = _decode_event(envelope)
                            if event.aggregate_id != aggregate_id:
                                raise ChipError("Stored chip identity mismatch")
                            events.append(event)
                        return events
                    finally:
                        cur.close()
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        with self._lock:
            if self._sql_dsn:
                with self._connection("chip-list") as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute("SELECT DISTINCT aggregate_id FROM dbo.chip_events ORDER BY aggregate_id")
                        return [row[0] for row in cur.fetchall()]
                    finally:
                        cur.close()
            return list(self._streams.keys())

    def _persist_sql(self, aggregate_id: str, base_version: int,
                    events: List[DomainEvent]) -> None:
        with self._connection(events[0].correlation_id) as conn:
            cur = conn.cursor()
            try:
                cur.execute("SELECT COALESCE(MAX(version), 0) FROM dbo.chip_events WITH (UPDLOCK, HOLDLOCK) WHERE aggregate_id = ?", (aggregate_id,))
                if cur.fetchone()[0] != base_version:
                    raise ConcurrencyError("Stale chip stream version")
                for i, evt in enumerate(events):
                    cur.execute(
                        """INSERT INTO dbo.chip_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (aggregate_id, base_version + i + 1, evt.event_id, evt.event_type,
                         evt.correlation_id, evt.occurred_at.isoformat(), json.dumps(evt.envelope())))
                conn.commit()
            finally:
                cur.close()


def _decode_event(raw: str) -> DomainEvent:
    envelope = json.loads(raw)
    for name in chip_domain.__all__:
        event_class = getattr(chip_domain, name)
        if isinstance(event_class, type) and issubclass(event_class, DomainEvent):
            if event_class("", "").event_type == envelope["eventType"]:
                return event_class(
                    aggregate_id=envelope["aggregateId"], correlation_id=envelope["correlationId"],
                    event_id=envelope["eventId"], occurred_at=datetime.fromisoformat(envelope["occurredAt"]),
                    **envelope["payload"],
                )
    raise ChipError("Unknown stored chip event type")


class Repository:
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

    def exists(self, aggregate_id: str) -> bool:
        return bool(self._store.load(aggregate_id))

    def all_ids(self) -> List[str]:
        return self._store.all_ids()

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
    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv("KORECHIP_EVENT_TOPIC", "korenet-card-events").strip()
        self._sender = None
        if self._sb_fqdn:
            self._init_bus()

    def _init_bus(self) -> None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._sender = client.get_topic_sender(topic_name=self._topic)
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "BUS_INIT_FAILED", str(exc), correlation_id="startup")

    def publish(self, event: DomainEvent) -> None:
        env = event.envelope()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(ServiceBusMessage(
                    json.dumps(env), content_type="application/json",
                    correlation_id=event.correlation_id))
            except Exception as exc:  # pragma: no cover - infra dependent
                emit_error("infrastructure", "BUS_PUBLISH_FAILED", str(exc),
                           correlation_id=event.correlation_id)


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
