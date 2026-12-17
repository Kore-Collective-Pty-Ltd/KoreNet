"""KoreTradeX event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
SQL Server ``trade_events`` when KORENET_SQL_CONNECTION_STRING is present.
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

from sql_event_store import SqlEventStore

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


class EventStore(SqlEventStore):
    def __init__(self) -> None:
        required = os.getenv("KORETRADEX_REQUIRE_PERSISTENCE", "false").lower() == "true"
        if required and not os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip():
            emit_error("infrastructure", "SQL_CONFIG_MISSING", "SQL persistence required", correlation_id="startup", severity="CRITICAL")
            raise RuntimeError("KoreTradeX durable persistence is required but not configured")
        super().__init__(SERVICE, DomainEvent, TradeError, ConcurrencyError, emit_error)

    @property
    def durable(self) -> bool:
        return bool(self._dsn)

    @property
    def backend(self) -> str:
        return "sqlserver" if self.durable else "memory"

    def _decode(self, envelope):
        return event_from_envelope(envelope)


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
