"""Real-Time Event Fabric (foundation capability #7) — canonical envelope,
doctrine topic routing, and a multi-sink publisher.

Every KoreNet component emits events through this fabric. The canonical envelope
always carries ``correlationId``, ``severity``, ``source``, ``timestamp`` and an
``eventType`` (copilot-instructions.md §6/§7). stdout is the always-available
durable sink that satisfies NO_EVENT_NO_ACTION; Service Bus, Event Hub and Event
Grid activate from environment and are best-effort (failures are logged, never
raised — NO_SILENT_FAILURES).

Sinks (all optional, env-activated, Workload Identity auth):
  * Service Bus  — commands/errors        (SERVICE_BUS_NAMESPACE_FQDN + topic)
  * Event Hub    — high-volume streams     (EVENT_HUB_FQDN + EVENT_HUB_NAME)
  * Event Grid   — fan-out notifications    (EVENT_GRID_ENDPOINT)
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

VALID_SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

# Doctrine error-routing table (copilot-instructions.md §7 / AGENTS.md).
_CATEGORY_TOPIC = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "infra": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
}


def route_topic(category: str) -> str:
    """Map an error category to its Service Bus topic (fail-closed → infra)."""
    return _CATEGORY_TOPIC.get(category.lower(), "korenet-infrastructure-errors")


def new_correlation_id() -> str:
    return str(uuid.uuid4())


class EventValidationError(ValueError):
    """Raised when an envelope is missing required fields (fail-closed)."""


def build_envelope(
    event_type: str,
    correlation_id: str,
    source: str,
    payload: Optional[Dict[str, Any]] = None,
    severity: str = "LOW",
    causation_id: Optional[str] = None,
    schema_version: str = "1.0",
) -> Dict[str, Any]:
    """Construct + validate the canonical event envelope (inner ``korenet_event``)."""
    if not event_type or not event_type.strip():
        raise EventValidationError("eventType is required")
    if not correlation_id or not correlation_id.strip():
        raise EventValidationError("correlationId is required")
    if not source or not source.strip():
        raise EventValidationError("source is required")
    if severity not in VALID_SEVERITIES:
        raise EventValidationError(
            f"severity must be one of {VALID_SEVERITIES}, got {severity!r}"
        )
    envelope: Dict[str, Any] = {
        "schemaVersion": schema_version,
        "eventType": event_type,
        "correlationId": correlation_id,
        "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
    }
    if causation_id:
        envelope["causationId"] = causation_id
    if payload:
        envelope.update(payload)
    return envelope


# ------------------------------------------------------------------ sinks
class _StdoutSink:
    """Always-available durable sink (structured JSON to stdout)."""

    name = "stdout"

    def __init__(self, logger: logging.Logger) -> None:
        self._log = logger

    def publish(self, envelope: Dict[str, Any], wrapper: Dict[str, Any]) -> None:
        self._log.info(json.dumps(wrapper))


class _ServiceBusSink:
    name = "servicebus"

    def __init__(self, fqdn: str, topic: str) -> None:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient, TransportType

        self._topic = topic
        client = ServiceBusClient(
            fqdn,
            DefaultAzureCredential(),
            transport_type=TransportType.AmqpOverWebsocket,
        )
        self._client = client
        self._sender = client.get_topic_sender(topic_name=topic)

    def publish(self, envelope: Dict[str, Any], wrapper: Dict[str, Any]) -> None:
        from azure.servicebus import ServiceBusMessage

        # Route errors to the doctrine topic when a category is present.
        topic = envelope.get("topic", self._topic)
        if topic != self._topic and topic not in _CATEGORY_TOPIC.values():
            raise EventValidationError("Event requested an unapproved error topic")
        sender = (
            self._sender
            if topic == self._topic
            else self._client.get_topic_sender(topic_name=topic)
        )
        try:
            sender.send_messages(ServiceBusMessage(json.dumps(envelope)))
        finally:
            if sender is not self._sender:
                sender.close()


class _EventHubSink:
    name = "eventhub"

    def __init__(self, fqdn: str, hub: str) -> None:
        from azure.eventhub import EventHubProducerClient
        from azure.identity import DefaultAzureCredential

        self._producer = EventHubProducerClient(
            fully_qualified_namespace=fqdn,
            eventhub_name=hub,
            credential=DefaultAzureCredential(),
        )

    def publish(self, envelope: Dict[str, Any], wrapper: Dict[str, Any]) -> None:
        from azure.eventhub import EventData

        batch = self._producer.create_batch()
        batch.add(EventData(json.dumps(envelope)))
        self._producer.send_batch(batch)


class _EventGridSink:
    name = "eventgrid"

    def __init__(self, endpoint: str) -> None:
        from azure.eventgrid import EventGridPublisherClient
        from azure.identity import DefaultAzureCredential

        self._client = EventGridPublisherClient(endpoint, DefaultAzureCredential())

    def publish(self, envelope: Dict[str, Any], wrapper: Dict[str, Any]) -> None:
        from azure.eventgrid import EventGridEvent

        self._client.send(
            EventGridEvent(
                subject=envelope.get("source", "korenet"),
                event_type=envelope["eventType"],
                data=envelope,
                data_version=envelope.get("schemaVersion", "1.0"),
            )
        )


class EventPublisher:
    """Fans an envelope out to stdout + every configured cloud sink.

    Cloud sinks are best-effort: a sink failure is logged as a nested event and
    never propagates, so event emission cannot block an action (the stdout record
    already satisfies NO_EVENT_NO_ACTION)."""

    def __init__(
        self,
        service: str,
        version: str = "1.0.0",
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._service = service
        self._version = version
        self._log = logger or _default_logger(service)
        self._lock = threading.RLock()
        self._last_confirmed: Dict[str, Tuple[float, str]] = {}
        self._last_failed: Dict[str, float] = {}
        self._stdout = _StdoutSink(self._log)
        self._cloud_sinks: List[Any] = []
        self._init_cloud_sinks()

    def _init_cloud_sinks(self) -> None:
        sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        sb_topic = os.getenv(
            "KORENET_PRIME_EVENT_TOPIC", os.getenv("EVENT_TOPIC", "sentinel-events")
        ).strip()
        eh_fqdn = os.getenv("EVENT_HUB_FQDN", "").strip()
        eh_name = os.getenv("EVENT_HUB_NAME", "").strip()
        eg_endpoint = os.getenv("EVENT_GRID_ENDPOINT", "").strip()

        for label, factory in (
            (
                "servicebus",
                lambda: _ServiceBusSink(sb_fqdn, sb_topic) if sb_fqdn else None,
            ),
            (
                "eventhub",
                lambda: (
                    _EventHubSink(eh_fqdn, eh_name) if eh_fqdn and eh_name else None
                ),
            ),
            ("eventgrid", lambda: _EventGridSink(eg_endpoint) if eg_endpoint else None),
        ):
            try:
                sink = factory()
            except Exception as exc:  # never block startup on a bad sink
                sink = None
                self._log.warning(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "eventfabric.sink.unavailable",
                                "sink": label,
                                "reason": str(exc),
                            },
                            "service": self._service,
                        }
                    )
                )
            if sink is not None:
                self._cloud_sinks.append(sink)

    def describe_sinks(self) -> List[str]:
        return [self._stdout.name] + [s.name for s in self._cloud_sinks]

    def delivery_confirmed(self, sink: str, max_age_seconds: float = 180) -> bool:
        with self._lock:
            receipt = self._last_confirmed.get(sink)
            return bool(
                receipt
                and time.monotonic() - receipt[0] <= max_age_seconds
                and self._last_failed.get(sink, 0) <= receipt[0]
            )

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        severity: str = "LOW",
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build, validate, and fan out an event. Returns the envelope.

        Validation errors are fail-closed (raised). Cloud-sink errors are logged
        and swallowed after the stdout record is written."""
        envelope = build_envelope(
            event_type=event_type,
            correlation_id=correlation_id,
            source=self._service,
            payload=payload,
            severity=severity,
            causation_id=causation_id,
        )
        wrapper = {
            "korenet_event": envelope,
            "service": self._service,
            "version": self._version,
        }
        # 1) Always-available durable record first.
        self._stdout.publish(envelope, wrapper)
        # 2) Best-effort cloud fan-out.
        with self._lock:
            for sink in self._cloud_sinks:
                try:
                    sink.publish(envelope, wrapper)
                    self._last_confirmed[sink.name] = (
                        time.monotonic(),
                        datetime.now(timezone.utc).isoformat(),
                    )
                except Exception as exc:  # NO_SILENT_FAILURES: record, do not raise
                    self._last_failed[sink.name] = time.monotonic()
                    self._log.warning(
                        json.dumps(
                            {
                                "korenet_event": {
                                    "eventType": "eventfabric.publish.failed",
                                    "sink": sink.name,
                                    "correlationId": correlation_id,
                                    "reasonType": type(exc).__name__,
                                },
                                "service": self._service,
                            }
                        )
                    )
        return envelope


def _default_logger(service: str) -> logging.Logger:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
    return logging.getLogger(service)
