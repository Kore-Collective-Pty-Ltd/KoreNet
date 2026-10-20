"""SQL Server-authoritative event streams with explicit in-memory test storage."""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

from sql_event_store import SqlEventStore

from domain import (DomainEvent, LedgerError, AccountOpened, JournalPosted, AccountFrozen,
                    PaymentDrafted, PaymentValidated, PaymentProposed, PaymentRejected)

_log = logging.getLogger("korebank-ledger")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "korebank-ledger"
T = TypeVar("T")


class ConcurrencyError(LedgerError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore(SqlEventStore):
    def __init__(self, *, memory: bool = False) -> None:
        if not os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip() and not memory:
            raise RuntimeError("SQL Server configuration is required; memory mode is test-only and explicit")
        super().__init__(SERVICE, DomainEvent, LedgerError, ConcurrencyError, emit_error)

    def _decode(self, envelope):
        return decode_event(envelope)

    def assert_ready(self) -> None:
        if self._dsn:
            from contextlib import closing
            with closing(self._connect()) as connection:
                connection.execute("SELECT TOP (0) aggregate_id,version FROM dbo.bankledger_events").fetchall()

    def append(self, aggregate_id, expected_version, events):
        if len({event.event_id for event in events}) != len(events):
            raise LedgerError("Duplicate event IDs in append")
        try:
            return super().append(aggregate_id, expected_version, events)
        except ConcurrencyError:
            raise
        except LedgerError as error:
            if self._dsn and str(error) == "SQL event append failed":
                raise RuntimeError("SQL append outcome unknown; reconcile event IDs before retry") from error
            raise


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
