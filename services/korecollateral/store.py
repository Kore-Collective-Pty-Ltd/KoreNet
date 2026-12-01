"""KoreCollateral event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
SQL Server ``collateral_events`` when KORENET_SQL_CONNECTION_STRING is present.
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
from typing import Callable, Dict, List, Optional, TypeVar

from sql_event_store import SqlEventStore

from domain import CollateralError, DomainEvent

_log = logging.getLogger("korecollateral")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "korecollateral"
T = TypeVar("T")


class ConcurrencyError(CollateralError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore(SqlEventStore):
    def __init__(self) -> None:
        super().__init__(SERVICE, DomainEvent, CollateralError, ConcurrencyError, emit_error)


class Repository:
    def __init__(
        self,
        store: EventStore,
        publisher: "EventPublisher",
        rehydrate: Callable[[str, List[DomainEvent]], T],
    ) -> None:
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
            "KORECOLLATERAL_EVENT_TOPIC", "korenet-collateral-events"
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
