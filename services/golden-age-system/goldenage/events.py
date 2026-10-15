"""EventBus fan-out for G.A.S. — transactional outbox over Azure Service Bus.

Domain events are always written to the outbox in the same operation as the
state change they describe; a background dispatcher drains the outbox to the
bus. No event is emitted without a persisted intent — a crashed process
resumes delivery after restart (at-least-once; consumers dedupe on
``correlationId`` + ``receiptId`` / ``evaluationId``).

When Service Bus is unconfigured the dispatcher is inert and pending depth
is surfaced on readiness — queued events are never silently discarded and
never reported as published.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

logger = logging.getLogger("golden-age-system.events")


class ServiceBusPublisher:
    """Real Service Bus publisher (azure-servicebus). Fails closed on
    construction without a namespace; never a log-only fake."""

    def __init__(self, fqdn: str):
        if not fqdn.strip():
            raise ValueError("SERVICE_BUS_NAMESPACE_FQDN is required")
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        self._client = ServiceBusClient(
            fully_qualified_namespace=fqdn,
            credential=DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            ),
        )
        self._senders: dict[str, Any] = {}
        self._lock = threading.Lock()

    def _sender(self, topic: str):
        with self._lock:
            sender = self._senders.get(topic)
            if sender is None:
                sender = self._client.get_topic_sender(topic_name=topic)
                self._senders[topic] = sender
            return sender

    def publish(self, topic: str, event: dict, correlation_id: str = "") -> None:
        from azure.servicebus import ServiceBusMessage

        body = json.dumps(event, sort_keys=True, default=str)
        message = ServiceBusMessage(
            body,
            content_type="application/json",
            subject=event.get("eventType", "gas.event"),
            correlation_id=correlation_id or event.get("correlationId") or None,
        )
        self._sender(topic).send_messages(message)

    def close(self) -> None:
        try:
            for sender in self._senders.values():
                sender.close()
            self._client.close()
        except Exception:
            logger.exception("ServiceBusPublisher close failed")


class OutboxDispatcher:
    """Background thread draining the durable outbox to the bus."""

    def __init__(self, store, publisher: ServiceBusPublisher | None, interval: int = 15):
        self._store = store
        self._publisher = publisher
        self._interval = max(5, int(interval))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None
        self.last_dispatch_at: str | None = None
        self.dispatched_total = 0

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def configured(self) -> bool:
        return self._publisher is not None

    def start(self) -> None:
        if self._publisher is None or self.running:
            return
        self._thread = threading.Thread(
            target=self._loop, name="gas-outbox-dispatcher", daemon=True
        )
        self._thread.start()
        logger.info("G.A.S. outbox dispatcher started (interval=%ss)", self._interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.dispatch_once()
            except Exception:
                logger.exception("outbox dispatch pass failed")
            self._stop.wait(self._interval)

    def dispatch_once(self) -> int:
        if self._publisher is None:
            return 0
        batch = self._store.claim_outbox(25)
        sent = 0
        for row in batch:
            try:
                self._publisher.publish(
                    row["topic"], row["payload"], row.get("correlation_id") or ""
                )
                self._store.mark_outbox_published(row["outbox_id"])
                sent += 1
            except Exception as exc:
                self._store.mark_outbox_failed(row["outbox_id"])
                self.last_error = type(exc).__name__
                logger.error(
                    "outbox publish failed for %s (%s): %s",
                    row["outbox_id"],
                    row.get("event_type"),
                    type(exc).__name__,
                )
        if sent:
            self.dispatched_total += sent
            self.last_dispatch_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return sent
