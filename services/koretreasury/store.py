"""KoreTreasury event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
PostgreSQL ``treasury_events`` when KORENET_PG_CONNECTION_STRING is present.
Optimistic concurrency on version; errors route to mapped korenet-*-errors
topics. Every event is published to Service Bus (best-effort) and always logged
as a canonical envelope on stdout (NO_EVENT_NO_ACTION).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar

from domain import DomainEvent, TreasuryError

_log = logging.getLogger("koretreasury")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koretreasury"
T = TypeVar("T")


class ConcurrencyError(TreasuryError):
    """Raised when an append is attempted with a stale expected version."""


_EVENT_TYPES = {
    event_type.__name__: event_type for event_type in DomainEvent.__subclasses__()
}


def event_from_envelope(envelope: Dict[str, Any]) -> DomainEvent:
    """Decode a persisted canonical envelope into its concrete domain event."""
    event_type_name = (
        envelope.get("eventType", "")
        .removeprefix("korenet.treasury.")
        .removesuffix(".v1")
    )
    class_name = "".join(part.capitalize() for part in event_type_name.split("_"))
    event_type = _EVENT_TYPES.get(class_name)
    if event_type is None:
        raise TreasuryError(
            f"unsupported persisted event type: {envelope.get('eventType')}"
        )
    try:
        occurred_at = datetime.fromisoformat(envelope["occurredAt"])
        return event_type(
            aggregate_id=envelope["aggregateId"],
            correlation_id=envelope["correlationId"],
            event_id=envelope["eventId"],
            occurred_at=occurred_at,
            **envelope.get("payload", {}),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise TreasuryError("invalid persisted treasury event envelope") from exc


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
                conn.execute("""CREATE TABLE IF NOT EXISTS treasury_events (
                           aggregate_id TEXT NOT NULL, version INTEGER NOT NULL,
                           event_id TEXT NOT NULL, event_type TEXT NOT NULL,
                           correlation_id TEXT NOT NULL, occurred_at TIMESTAMPTZ NOT NULL,
                           envelope JSONB NOT NULL,
                           PRIMARY KEY (aggregate_id, version))""")
                conn.commit()
            self._pg_ready = True
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure", "PG_INIT_FAILED", str(exc), correlation_id="startup"
            )
            raise TreasuryError(
                "configured treasury persistence is unavailable"
            ) from exc

    def append(
        self, aggregate_id: str, expected_version: int, events: List[DomainEvent]
    ) -> None:
        if not events:
            return
        with self._lock:
            stream = self.load(aggregate_id)
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}"
                )
            if self._pg_ready:
                self._persist_pg(aggregate_id, expected_version, events)
            stream.extend(events)
            self._streams[aggregate_id] = stream

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            if self._pg_ready:
                return self._load_pg(aggregate_id)
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        with self._lock:
            if self._pg_ready:
                return self._all_ids_pg()
            return list(self._streams.keys())

    def _load_pg(self, aggregate_id: str) -> List[DomainEvent]:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                rows = conn.execute(
                    """SELECT envelope FROM treasury_events
                       WHERE aggregate_id = %s ORDER BY version""",
                    (aggregate_id,),
                ).fetchall()
            return [
                event_from_envelope(
                    row[0] if isinstance(row[0], dict) else json.loads(row[0])
                )
                for row in rows
            ]
        except TreasuryError:
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "PG_LOAD_FAILED",
                str(exc),
                correlation_id="treasury-read",
            )
            raise TreasuryError("failed to load treasury event stream") from exc

    def _all_ids_pg(self) -> List[str]:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                rows = conn.execute(
                    "SELECT DISTINCT aggregate_id FROM treasury_events ORDER BY aggregate_id"
                ).fetchall()
            return [str(row[0]) for row in rows]
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "PG_LIST_FAILED",
                str(exc),
                correlation_id="treasury-read",
            )
            raise TreasuryError("failed to list treasury event streams") from exc

    def _persist_pg(
        self, aggregate_id: str, base_version: int, events: List[DomainEvent]
    ) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                for i, evt in enumerate(events):
                    conn.execute(
                        """INSERT INTO treasury_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (
                            aggregate_id,
                            base_version + i + 1,
                            evt.event_id,
                            evt.event_type,
                            evt.correlation_id,
                            evt.occurred_at,
                            json.dumps(evt.envelope()),
                        ),
                    )
                conn.commit()
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "PG_APPEND_FAILED",
                str(exc),
                correlation_id=events[0].correlation_id,
            )
            raise ConcurrencyError("failed to persist treasury events") from exc


class Repository:
    def __init__(
        self,
        store: EventStore,
        publisher: "EventPublisher",
        rehydrate: Callable[[str, List[DomainEvent]], T],
        root_event_type: Type[DomainEvent],
    ) -> None:
        self._store = store
        self._publisher = publisher
        self._rehydrate = rehydrate
        self._root_event_type = root_event_type

    def load(self, aggregate_id: str) -> Optional[T]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return self._rehydrate(aggregate_id, events)

    def list_all(self) -> List[T]:
        aggregates: List[T] = []
        for aggregate_id in self._store.all_ids():
            events = self._store.load(aggregate_id)
            if events and isinstance(events[0], self._root_event_type):
                aggregates.append(self._rehydrate(aggregate_id, events))
        return aggregates

    def save_new(self, aggregate_id: str, events: List[DomainEvent]) -> None:
        self._store.append(aggregate_id, 0, events)
        for e in events:
            self._publisher.publish(e)

    def append(
        self, aggregate_id: str, new_events: List[DomainEvent], expected_version: int
    ) -> None:
        self._store.append(aggregate_id, expected_version, new_events)
        for e in new_events:
            self._publisher.publish(e)

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [e.envelope() for e in self._store.load(aggregate_id)]


class EventPublisher:
    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv(
            "KORETREASURY_EVENT_TOPIC", "korenet-treasury-events"
        ).strip()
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
            emit_error(
                "infrastructure", "BUS_INIT_FAILED", str(exc), correlation_id="startup"
            )

    def publish(self, event: DomainEvent) -> None:
        env = event.envelope()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(env),
                        content_type="application/json",
                        correlation_id=event.correlation_id,
                    )
                )
            except Exception as exc:  # pragma: no cover - infra dependent
                emit_error(
                    "infrastructure",
                    "BUS_PUBLISH_FAILED",
                    str(exc),
                    correlation_id=event.correlation_id,
                )


_ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}


def emit_error(
    category: str,
    code: str,
    message: str,
    *,
    correlation_id: str,
    severity: str = "HIGH",
) -> None:
    _log.error(
        json.dumps(
            {
                "korenet_error": {
                    "correlationId": correlation_id,
                    "severity": severity,
                    "topic": _ERROR_TOPICS.get(
                        category, "korenet-infrastructure-errors"
                    ),
                    "source": SERVICE,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "error": {"code": code, "message": message, "category": category},
                }
            }
        )
    )
