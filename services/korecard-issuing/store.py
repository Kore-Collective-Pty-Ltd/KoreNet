"""KoreCard event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
PostgreSQL ``card_events`` when KORENET_PG_CONNECTION_STRING is present.
Optimistic concurrency on version; errors route to mapped korenet-*-errors
topics. Every event is published to Service Bus (best-effort) and always logged
as a canonical envelope on stdout (NO_EVENT_NO_ACTION).
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

import domain as _domain
from domain import CardError, DomainEvent

_log = logging.getLogger("korecard-issuing")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "korecard-issuing"
T = TypeVar("T")

_BASE_EVENT_FIELDS = {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
_EVENT_TYPE_RE = re.compile(r"korenet\.card\.([a-z_]+)\.v1")


def event_from_envelope(env: Dict) -> Optional[DomainEvent]:
    """Rebuild a DomainEvent from a persisted canonical envelope.

    Maps ``korenet.card.<snake>.v1`` to the ``<Snake>`` dataclass in domain.py and
    fills only declared fields — unknown payload keys are ignored. Returns None
    for envelopes that do not match the card schema, so a foreign or corrupt row
    can never hydrate into state.
    """
    match = _EVENT_TYPE_RE.fullmatch(str(env.get("eventType", "")))
    if not match:
        return None
    cls_name = "".join(part.capitalize() for part in match.group(1).split("_"))
    cls = getattr(_domain, cls_name, None)
    if not isinstance(cls, type) or not issubclass(cls, DomainEvent):
        return None
    payload = env.get("payload")
    fields = getattr(cls, "__dataclass_fields__", {})
    kwargs = {
        key: value for key, value in (payload.items() if isinstance(payload, dict) else [])
        if key in fields and key not in _BASE_EVENT_FIELDS
    }
    try:
        occurred = datetime.fromisoformat(str(env.get("occurredAt", "")))
    except ValueError:
        occurred = datetime.now(timezone.utc)
    return cls(
        aggregate_id=str(env.get("aggregateId", "")),
        correlation_id=str(env.get("correlationId", "")),
        event_id=str(env.get("eventId", "")),
        occurred_at=occurred,
        **kwargs,
    )


class ConcurrencyError(CardError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._pg_dsn = os.getenv("KORENET_PG_CONNECTION_STRING", "").strip() or None
        self._pg_ready = False
        if self._pg_dsn:
            self._init_pg()

    def _init_pg(self) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS card_events (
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
            if self._pg_ready:
                current = len(self._load_pg(aggregate_id))
            else:
                current = len(self._streams.get(aggregate_id, []))
            if current != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {current}")
            # Persist first: an event that cannot reach the log never happened.
            if self._pg_ready:
                self._persist_pg(aggregate_id, expected_version, events)
            stream = self._streams.setdefault(aggregate_id, [])
            stream.extend(events)

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            # With PostgreSQL configured it is the source of truth: every load
            # rehydrates from the event log so multi-worker and multi-replica
            # deployments observe one shared stream. Memory is write-through
            # only; without PG the in-memory stream is all there is.
            if self._pg_ready:
                events = self._load_pg(aggregate_id)
                self._streams[aggregate_id] = list(events)
                return events
            return list(self._streams.get(aggregate_id, []))

    def _load_pg(self, aggregate_id: str) -> List[DomainEvent]:
        if not self._pg_ready:
            return []
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                rows = conn.execute(
                    """SELECT envelope FROM card_events
                       WHERE aggregate_id = %s ORDER BY version""",
                    (aggregate_id,)).fetchall()
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_LOAD_FAILED", str(exc),
                       correlation_id="load")
            return []
        events: List[DomainEvent] = []
        for (envelope,) in rows:
            if isinstance(envelope, str):
                try:
                    envelope = json.loads(envelope)
                except ValueError:
                    continue
            evt = event_from_envelope(envelope) if isinstance(envelope, dict) else None
            if evt is not None:
                events.append(evt)
        return events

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
                        """INSERT INTO card_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (aggregate_id, base_version + i + 1, evt.event_id, evt.event_type,
                         evt.correlation_id, evt.occurred_at, json.dumps(evt.envelope())))
                conn.commit()
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_APPEND_FAILED", str(exc),
                       correlation_id=events[0].correlation_id)
            # Fail closed: an event that did not persist must not be treated as
            # applied — surface it so the caller reports failure, not success.
            raise CardError(f"event persist failed: {exc}") from exc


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
        self._topic = os.getenv("KORECARD_EVENT_TOPIC", "korenet-card-events").strip()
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
