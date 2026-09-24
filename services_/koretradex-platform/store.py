"""KoreTradeX event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
PostgreSQL ``trade_events`` when KORENET_PG_CONNECTION_STRING is present.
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
from typing import Callable, Dict, List, Optional, Type, TypeVar

from domain import (
    CounterpartyAssessed,
    CounterpartyExposureSet,
    CounterpartyLimitSet,
    CounterpartyReactivated,
    CounterpartyRegistered,
    CounterpartySuspended,
    DocumentsPresented,
    DomainEvent,
    InvoiceDisputed,
    InvoiceFinanceProposed,
    InvoiceRegistered,
    InvoiceSettlementProposed,
    InvoiceVerified,
    InvoiceWrittenOff,
    LcCancelled,
    LcDrafted,
    LcExamined,
    LcIssued,
    LcPaymentProposed,
    LcRejected,
    TradeError,
)

_log = logging.getLogger("koretradex-platform")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koretradex-platform"
T = TypeVar("T")

_EVENT_CLASSES: tuple[Type[DomainEvent], ...] = (
    LcDrafted,
    LcIssued,
    DocumentsPresented,
    LcExamined,
    LcPaymentProposed,
    LcRejected,
    LcCancelled,
    InvoiceRegistered,
    InvoiceVerified,
    InvoiceFinanceProposed,
    InvoiceSettlementProposed,
    InvoiceDisputed,
    InvoiceWrittenOff,
    CounterpartyRegistered,
    CounterpartyAssessed,
    CounterpartyLimitSet,
    CounterpartyExposureSet,
    CounterpartySuspended,
    CounterpartyReactivated,
)


def _event_type(event_class: Type[DomainEvent]) -> str:
    name = event_class.__name__
    snake = "".join(("_" + char.lower()) if char.isupper() else char for char in name).lstrip("_")
    return f"korenet.trade.{snake}.v1"


_EVENT_BY_TYPE = {_event_type(event_class): event_class for event_class in _EVENT_CLASSES}


def event_from_envelope(raw_envelope: object) -> DomainEvent:
    envelope = json.loads(raw_envelope) if isinstance(raw_envelope, str) else raw_envelope
    if not isinstance(envelope, dict):
        raise TradeError("stored trade event envelope is not an object")
    event_type = str(envelope.get("eventType") or "")
    event_class = _EVENT_BY_TYPE.get(event_type)
    if event_class is None:
        raise TradeError(f"unsupported stored trade event type: {event_type!r}")
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise TradeError(f"stored trade event payload is invalid: {event_type}")
    try:
        occurred_at = datetime.fromisoformat(str(envelope["occurredAt"]).replace("Z", "+00:00"))
        return event_class(
            aggregate_id=str(envelope["aggregateId"]),
            correlation_id=str(envelope["correlationId"]),
            event_id=str(envelope["eventId"]),
            occurred_at=occurred_at,
            **payload,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise TradeError(f"stored trade event is malformed: {event_type}") from error


class ConcurrencyError(TradeError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._pg_dsn = os.getenv("KORENET_PG_CONNECTION_STRING", "").strip() or None
        self._require_persistence = os.getenv("KORETRADEX_REQUIRE_PERSISTENCE", "false").lower() == "true"
        self._pg_ready = False
        if self._pg_dsn:
            self._init_pg()
        elif self._require_persistence:
            emit_error(
                "infrastructure",
                "PG_CONFIG_MISSING",
                "KORENET_PG_CONNECTION_STRING is required in production",
                correlation_id="startup",
                severity="CRITICAL",
            )
            raise RuntimeError("KoreTradeX durable persistence is required but not configured")

    @property
    def durable(self) -> bool:
        return self._pg_ready

    @property
    def backend(self) -> str:
        return "postgresql" if self._pg_ready else "memory"

    def _init_pg(self) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS trade_events (
                           aggregate_id TEXT NOT NULL, version INTEGER NOT NULL,
                           event_id TEXT NOT NULL, event_type TEXT NOT NULL,
                           correlation_id TEXT NOT NULL, occurred_at TIMESTAMPTZ NOT NULL,
                           envelope JSONB NOT NULL,
                           PRIMARY KEY (aggregate_id, version))""")
                conn.commit()
            self._pg_ready = True
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_INIT_FAILED", str(exc), correlation_id="startup")
            if self._require_persistence:
                raise RuntimeError("KoreTradeX durable persistence initialization failed") from exc

    def append(self, aggregate_id: str, expected_version: int,
               events: List[DomainEvent]) -> None:
        if not events:
            return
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

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        if self._pg_ready:
            return self._load_pg(aggregate_id)
        with self._lock:
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        if self._pg_ready:
            return self._all_ids_pg()
        with self._lock:
            return list(self._streams.keys())

    def _load_pg(self, aggregate_id: str) -> List[DomainEvent]:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                rows = conn.execute(
                    "SELECT envelope FROM trade_events WHERE aggregate_id = %s ORDER BY version",
                    (aggregate_id,),
                ).fetchall()
            return [event_from_envelope(row[0]) for row in rows]
        except TradeError:
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_LOAD_FAILED", str(exc), correlation_id="read")
            raise TradeError("durable trade-event read failed") from exc

    def _all_ids_pg(self) -> List[str]:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                rows = conn.execute(
                    "SELECT DISTINCT aggregate_id FROM trade_events ORDER BY aggregate_id"
                ).fetchall()
            return [str(row[0]) for row in rows]
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_LIST_FAILED", str(exc), correlation_id="read")
            raise TradeError("durable trade-event listing failed") from exc

    def _persist_pg(self, aggregate_id: str, base_version: int,
                    events: List[DomainEvent]) -> None:
        try:
            import psycopg  # type: ignore

            with psycopg.connect(self._pg_dsn) as conn:  # type: ignore[arg-type]
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (aggregate_id,))
                actual_version = conn.execute(
                    "SELECT COALESCE(MAX(version), 0) FROM trade_events WHERE aggregate_id = %s",
                    (aggregate_id,),
                ).fetchone()[0]
                if actual_version != base_version:
                    raise ConcurrencyError(
                        f"stale version for {aggregate_id}: expected {base_version}, "
                        f"store has {actual_version}"
                    )
                for i, evt in enumerate(events):
                    conn.execute(
                        """INSERT INTO trade_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (aggregate_id, base_version + i + 1, evt.event_id, evt.event_type,
                         evt.correlation_id, evt.occurred_at, json.dumps(evt.envelope())))
                conn.commit()
        except ConcurrencyError:
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "PG_APPEND_FAILED", str(exc),
                       correlation_id=events[0].correlation_id)
            raise TradeError("durable trade-event append failed") from exc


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
        self._topic = os.getenv("KORETRADEX_EVENT_TOPIC", "korenet-trade-events").strip()
        self._required = os.getenv("KORETRADEX_REQUIRE_EVENTBUS", "false").lower() == "true"
        self._sender = None
        if self._sb_fqdn:
            self._init_bus()
        elif self._required:
            emit_error(
                "infrastructure",
                "BUS_CONFIG_MISSING",
                "SERVICE_BUS_NAMESPACE_FQDN is required in production",
                correlation_id="startup",
                severity="CRITICAL",
            )
            raise RuntimeError("KoreTradeX EventBus is required but not configured")

    @property
    def ready(self) -> bool:
        return self._sender is not None or not self._required

    def _init_bus(self) -> None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._sender = client.get_topic_sender(topic_name=self._topic)
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error("infrastructure", "BUS_INIT_FAILED", str(exc), correlation_id="startup")
            if self._required:
                raise RuntimeError("KoreTradeX EventBus initialization failed") from exc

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
                if self._required:
                    raise TradeError("KoreTradeX domain-event publication failed") from exc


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
