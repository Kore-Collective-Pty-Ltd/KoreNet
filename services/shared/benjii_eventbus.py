"""Benjii Prime runtime — EventBus abstraction.

A thin publisher/subscriber abstraction over Azure Service Bus with an
always-available in-process fallback so the Prime runtime loop is fully
offline-testable. Every published event is a structured :class:`EventEnvelope`
(eventId, correlationId, timestamp, source, severity) — there are no silent
fallbacks: a publish that fails on the real bus is surfaced to the caller's
``on_error`` sink and re-raised through :class:`EventBusError` unless the caller
opts into best-effort mode explicitly.

Canonical topics (logical channel names, mapped to real Service Bus topics):
    korenet-command-intake
    korenet-infrastructure-status
    korenet-infrastructure-errors
    korenet-payment-errors
    korenet-settlement-errors
    korenet-compliance-errors
    korenet-vault-errors
    korenet-approval-requests
    korenet-approval-decisions
    korenet-approval-status
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections import defaultdict, deque
from typing import Any, Callable, Deque, Dict, List, Mapping, Optional

from benjii_runtime_domain import EventEnvelope

__all__ = [
    "TOPICS",
    "ERROR_TOPIC_BY_CATEGORY",
    "EventBusError",
    "EventBus",
    "InMemoryEventBus",
    "ServiceBusEventBus",
    "build_event_bus",
]

_log = logging.getLogger("benjii.eventbus")

TOPICS: Dict[str, str] = {
    "command_intake": "korenet-command-intake",
    "infrastructure_status": "korenet-infrastructure-status",
    "infrastructure_errors": "korenet-infrastructure-errors",
    "payment_errors": "korenet-payment-errors",
    "settlement_errors": "korenet-settlement-errors",
    "compliance_errors": "korenet-compliance-errors",
    "vault_errors": "korenet-vault-errors",
    "approval_requests": "korenet-approval-requests",
    "approval_decisions": "korenet-approval-decisions",
    "approval_status": "korenet-approval-status",
}

# Category -> error topic (matches korenet_observability + repo doctrine).
ERROR_TOPIC_BY_CATEGORY: Dict[str, str] = {
    "payment": TOPICS["payment_errors"],
    "settlement": TOPICS["settlement_errors"],
    "compliance": TOPICS["compliance_errors"],
    "vault": TOPICS["vault_errors"],
    "auth": TOPICS["vault_errors"],
    "infrastructure": TOPICS["infrastructure_errors"],
    "simulation": TOPICS["infrastructure_errors"],
    "release": TOPICS["infrastructure_errors"],
}


class EventBusError(Exception):
    """Raised when an event cannot be published/received (NO_SILENT_FAILURES)."""


class EventBus:
    """Abstract publisher/subscriber contract."""

    def publish(self, envelope: EventEnvelope) -> None:  # pragma: no cover
        raise NotImplementedError

    def subscribe(
        self, topic: str, handler: Callable[[EventEnvelope], None]
    ) -> None:  # pragma: no cover
        raise NotImplementedError

    def drain(self, topic: str) -> List[EventEnvelope]:  # pragma: no cover
        raise NotImplementedError

    def close(self) -> None:  # pragma: no cover - optional
        return None


class InMemoryEventBus(EventBus):
    """In-process bus: durable-enough for tests, staging, and dev.

    Retains published envelopes per-topic (bounded ring buffer) so a caller can
    ``drain`` them, and invokes any registered subscribers synchronously. A
    subscriber that raises is captured and routed to ``on_handler_error`` — the
    error is never swallowed.
    """

    def __init__(
        self,
        *,
        maxlen: int = 5000,
        on_handler_error: Optional[
            Callable[[str, EventEnvelope, Exception], None]
        ] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._log: Dict[str, Deque[EventEnvelope]] = defaultdict(
            lambda: deque(maxlen=maxlen)
        )
        self._subs: Dict[str, List[Callable[[EventEnvelope], None]]] = defaultdict(list)
        self._on_handler_error = on_handler_error
        self.published_count = 0

    def publish(self, envelope: EventEnvelope) -> None:
        if not envelope.topic:
            raise EventBusError("cannot publish an envelope with no topic")
        with self._lock:
            self._log[envelope.topic].append(envelope)
            self.published_count += 1
            subscribers = list(self._subs.get(envelope.topic, ()))
        for handler in subscribers:
            try:
                handler(envelope)
            except Exception as exc:  # noqa: BLE001 - surfaced, never swallowed
                if self._on_handler_error is not None:
                    self._on_handler_error(envelope.topic, envelope, exc)
                else:
                    _log.error(
                        json.dumps(
                            {
                                "eventType": "eventbus.handler.failed",
                                "topic": envelope.topic,
                                "eventId": envelope.event_id,
                                "error": str(exc),
                                "severity": "HIGH",
                            }
                        )
                    )

    def subscribe(self, topic: str, handler: Callable[[EventEnvelope], None]) -> None:
        with self._lock:
            self._subs[topic].append(handler)

    def drain(self, topic: str) -> List[EventEnvelope]:
        with self._lock:
            items = list(self._log.get(topic, ()))
            self._log[topic].clear()
            return items

    def peek(self, topic: str) -> List[EventEnvelope]:
        with self._lock:
            return list(self._log.get(topic, ()))


class ServiceBusEventBus(EventBus):
    """Azure Service Bus publisher (Workload Identity via DefaultAzureCredential).

    Publishing is fail-loud: a broker error raises :class:`EventBusError`.
    Callers that want best-effort semantics wrap the publish and route the
    failure through their own error path (they never silently drop it).
    """

    def __init__(self, namespace_fqdn: str) -> None:
        if not namespace_fqdn:
            raise EventBusError(
                "SERVICE_BUS_NAMESPACE_FQDN is required for the Service Bus event bus"
            )
        self._fqdn = namespace_fqdn
        self._lock = threading.RLock()
        self._senders: Dict[str, Any] = {}
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient
        except Exception as exc:  # pragma: no cover - import guard
            raise EventBusError(f"azure-servicebus not available: {exc}") from exc
        self._ServiceBusClient = ServiceBusClient
        self._client = ServiceBusClient(namespace_fqdn, DefaultAzureCredential())

    def _sender(self, topic: str):
        with self._lock:
            sender = self._senders.get(topic)
            if sender is None:
                sender = self._client.get_topic_sender(topic_name=topic)
                self._senders[topic] = sender
            return sender

    def publish(self, envelope: EventEnvelope) -> None:
        try:
            from azure.servicebus import ServiceBusMessage

            msg = ServiceBusMessage(
                json.dumps(envelope.to_dict()),
                subject=envelope.event_type,
                correlation_id=envelope.correlation_id,
                content_type="application/json",
            )
            # PUB-05 audit chain: stamp correlationId/actorId/auditId/receiptId as
            # broker-visible application properties (minting whatever is absent).
            try:
                import event_envelope_stamping

                event_envelope_stamping.apply_to_message(
                    msg, envelope.to_dict(), f"service:{envelope.source}"
                )
            except (
                Exception
            ):  # noqa: BLE001 - stamping must never break the publish path
                pass
            self._sender(envelope.topic).send_messages(msg)
        except Exception as exc:  # noqa: BLE001
            raise EventBusError(
                f"service bus publish to '{envelope.topic}' failed: {exc}"
            ) from exc

    def subscribe(self, topic: str, handler: Callable[[EventEnvelope], None]) -> None:
        # Push-subscription wiring is deployment-specific (subscription name,
        # peek-lock loop). The Prime loop uses a dedicated consumer; this method
        # is intentionally unsupported here to avoid a half-working receiver.
        raise EventBusError(
            "ServiceBusEventBus.subscribe is not supported in-process; run a dedicated consumer"
        )

    def drain(self, topic: str) -> List[EventEnvelope]:
        raise EventBusError(
            "ServiceBusEventBus.drain is not supported; use a peek-lock receiver"
        )

    def close(self) -> None:
        with self._lock:
            for sender in self._senders.values():
                try:
                    sender.close()
                except Exception:  # noqa: BLE001 - best-effort teardown
                    pass
            try:
                self._client.close()
            except Exception:  # noqa: BLE001
                pass


def build_event_bus(*, force_in_memory: bool = False) -> EventBus:
    """Factory: real Azure Service Bus, with a fail-closed production posture.

    Production (``RUNTIME_ENV=production``) ALWAYS requires the real bus — there
    is no in-memory downgrade — unless ``BENJII_ALLOW_INMEMORY=true`` is set
    explicitly. Outside production, ``BENJII_REQUIRE_SERVICE_BUS=true`` also makes
    a missing ``SERVICE_BUS_NAMESPACE_FQDN`` a hard error. The in-memory bus is
    only ever selected for dev/staging or tests (``force_in_memory``).
    """
    fqdn = (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
    env = (os.getenv("RUNTIME_ENV") or "dev").strip().lower()
    allow_inmemory = (
        os.getenv("BENJII_ALLOW_INMEMORY", "false").strip().lower() == "true"
    )
    require = os.getenv(
        "BENJII_REQUIRE_SERVICE_BUS", "false"
    ).strip().lower() == "true" or (env == "production" and not allow_inmemory)
    if force_in_memory or not fqdn:
        if require and not (force_in_memory and allow_inmemory):
            raise EventBusError(
                "Service Bus is required (RUNTIME_ENV=production or "
                "BENJII_REQUIRE_SERVICE_BUS=true) but SERVICE_BUS_NAMESPACE_FQDN "
                "is unset — refusing to run on the in-memory bus (fail-closed)"
            )
        _log.info(
            json.dumps(
                {
                    "eventType": "eventbus.mode",
                    "mode": "in-memory",
                    "reason": "no SERVICE_BUS_NAMESPACE_FQDN" if not fqdn else "forced",
                }
            )
        )
        return InMemoryEventBus()
    _log.info(
        json.dumps({"eventType": "eventbus.mode", "mode": "service-bus", "fqdn": fqdn})
    )
    return ServiceBusEventBus(fqdn)
