"""KoreOne chip event store, repository & event publishing.

Same substrate as korecard-issuing and the other sovereign-stack verticals:
in-memory by default; PostgreSQL ``chip_events`` when KORENET_PG_CONNECTION_STRING
is present. Optimistic concurrency on version. Every event is published to Service
Bus (best-effort, default topic ``korenet-card-events`` so chip events fan into the
existing card event stream) and always logged as a canonical envelope on stdout
(NO_EVENT_NO_ACTION). Errors route to the mapped ``korenet-*-errors`` topics.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

from chip_domain import ChipError, DomainEvent

_log = logging.getLogger("koreone-chip")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koreone-chip"
T = TypeVar("T")

# .NET/semicolon connection-string key -> libpq conninfo key. The shared
# korenet-secrets DSN is stored in .NET format (Host=;Database=;Username=;...),
# which psycopg3 cannot parse. libpq URIs (postgres://) pass through unchanged.
_NET_TO_LIBPQ = {
    "host": "host", "server": "host", "data source": "host",
    "port": "port",
    "database": "dbname", "initial catalog": "dbname",
    "username": "user", "user id": "user", "userid": "user", "uid": "user", "user": "user",
    "password": "password", "pwd": "password",
    "ssl mode": "sslmode", "sslmode": "sslmode",
}


def normalize_dsn(dsn: str) -> str:
    """Return a psycopg-compatible conninfo string.

    Passes libpq URIs (postgres://, postgresql://) through unchanged; converts a
    .NET/semicolon connection string into libpq keyword/value form. Fail-closed:
    an unrecognised/empty DSN is returned unchanged for psycopg to reject loudly.
    """
    s = (dsn or "").strip()
    if not s or s.lower().startswith(("postgres://", "postgresql://")):
        return s
    if ";" not in s and "=" in s and s.split("=", 1)[0].strip().lower() in ("host", "dbname"):
        return s  # already libpq keyword/value form
    if ";" not in s:
        return s  # not a .NET string; let psycopg decide
    parts: Dict[str, str] = {}
    for seg in s.split(";"):
        seg = seg.strip()
        if not seg or "=" not in seg:
            continue
        raw_key, val = seg.split("=", 1)
        libpq_key = _NET_TO_LIBPQ.get(raw_key.strip().lower())
        if not libpq_key:
            continue
        val = val.strip()
        if libpq_key == "sslmode":
            val = val.lower()
        parts[libpq_key] = val
    if not parts.get("host") or not parts.get("dbname"):
        return s  # not enough to build a DSN; return as-is so psycopg errors clearly
    return " ".join(f"{k}={v}" for k, v in parts.items())


class ConcurrencyError(ChipError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        raw = os.getenv("KORENET_PG_CONNECTION_STRING", "").strip()
        self._pg_dsn = normalize_dsn(raw) or None
        self._pg_ready = False
        if self._pg_dsn:
            self._init_pg()

    def _init_pg(self) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS chip_events (
                           aggregate_id TEXT NOT NULL, version INTEGER NOT NULL,
                           event_id TEXT NOT NULL, event_type TEXT NOT NULL,
                           correlation_id TEXT NOT NULL, occurred_at TIMESTAMPTZ NOT NULL,
                           envelope JSONB NOT NULL,
                           PRIMARY KEY (aggregate_id, version))""")
                conn.commit()
            self._pg_ready = True
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_INIT_FAILED", str(exc), correlation_id="startup")

    def append(self, aggregate_id: str, expected_version: int,
               events: List[DomainEvent]) -> None:
        if not events:
            return
        with self._lock:
            stream = self._streams.setdefault(aggregate_id, [])
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}")
            stream.extend(events)
            if self._pg_ready:
                self._persist_pg(aggregate_id, expected_version, events)

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        with self._lock:
            return list(self._streams.keys())

    def _persist_pg(self, aggregate_id: str, base_version: int,
                    events: List[DomainEvent]) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                for i, evt in enumerate(events):
                    conn.execute(
                        """INSERT INTO chip_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (aggregate_id, base_version + i + 1, evt.event_id, evt.event_type,
                         evt.correlation_id, evt.occurred_at, json.dumps(evt.envelope())))
                conn.commit()
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_APPEND_FAILED", str(exc),
                       correlation_id=events[0].correlation_id)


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
