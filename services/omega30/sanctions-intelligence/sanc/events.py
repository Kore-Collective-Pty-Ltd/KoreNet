"""Structured event publishing to Azure Service Bus (fail-open logging).

Every event carries correlationId / causationId / timestampUtc / eventType.
Errors are additionally routed to the infrastructure error topic. If the bus is
unavailable the publisher logs and continues — screening intelligence must never
be blocked by a telemetry outage, but the failure is always recorded.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

try:  # pragma: no cover - import guard exercised only without the SDK present
    from azure.identity.aio import DefaultAzureCredential
    from azure.servicebus.aio import ServiceBusClient
    from azure.servicebus import ServiceBusMessage

    _SDK_AVAILABLE = True
except Exception:  # pragma: no cover
    DefaultAzureCredential = None  # type: ignore[assignment]
    ServiceBusClient = None  # type: ignore[assignment]
    ServiceBusMessage = None  # type: ignore[assignment]
    _SDK_AVAILABLE = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventPublisher:
    """Publishes domain events and routes errors to Service Bus."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None
        self._credential: Any = None
        self._senders: Dict[str, Any] = {}
        self._connected = False

    def _log(self, level: str, message: str, **fields: Any) -> None:
        record = {
            "timestamp": _now(),
            "level": level,
            "service": self._settings.service_name,
            "message": message,
        }
        record.update(fields)
        stream = sys.stderr if level in {"ERROR", "WARN"} else sys.stdout
        print(json.dumps(record, default=str), file=stream, flush=True)

    async def _init_bus(self) -> None:
        if self._connected:
            return
        if not _SDK_AVAILABLE or not self._settings.service_bus_fqdn:
            self._log(
                "WARN",
                "sanc.bus.unavailable",
                reason="service_bus_fqdn_unset" if _SDK_AVAILABLE else "sdk_missing",
            )
            return
        try:
            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
            for topic in {self._settings.event_topic, self._settings.error_topic}:
                if topic:
                    self._senders[topic] = self._client.get_topic_sender(topic)
            self._connected = True
            self._log(
                "INFO",
                "sanc.bus.connected",
                namespace=self._settings.service_bus_fqdn,
                topics=list(self._senders.keys()),
            )
        except Exception as exc:  # pragma: no cover - network dependent
            self._log("ERROR", "sanc.bus.unavailable", error=str(exc))
            self._connected = False

    async def _publish(self, topic: str, envelope: Dict[str, Any]) -> None:
        await self._init_bus()
        body = json.dumps(envelope, default=str)
        sender = self._senders.get(topic)
        if sender is None:
            self._log(
                "WARN", "sanc.publish_failed", topic=topic, reason="no_sender"
            )
            return
        try:
            await sender.send_messages(ServiceBusMessage(body))
        except Exception as exc:  # pragma: no cover - network dependent
            self._log(
                "ERROR", "sanc.publish_failed", topic=topic, error=str(exc)
            )

    async def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: str = "LOW",
        causation_id: Optional[str] = None,
    ) -> None:
        """Publish a domain event onto the configured event topic."""

        envelope = {
            "eventId": str(uuid.uuid4()),
            "eventType": event_type,
            "correlationId": correlation_id,
            "causationId": causation_id or correlation_id,
            "timestampUtc": _now(),
            "source": self._settings.service_name,
            "severity": severity,
            "data": data,
        }
        self._log("INFO", event_type, correlationId=correlation_id, severity=severity)
        await self._publish(self._settings.event_topic, envelope)

    async def route_error(
        self,
        code: str,
        message: str,
        correlation_id: str,
        severity: str = "MEDIUM",
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Route an error to the infrastructure error topic and logs."""

        envelope = {
            "eventId": str(uuid.uuid4()),
            "eventType": "sanc.error",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": _now(),
            "source": self._settings.service_name,
            "topic": self._settings.error_topic,
            "severity": severity,
            "category": "infrastructure",
            "error": {"code": code, "message": message, "category": "infrastructure"},
            "context": context or {},
        }
        self._log(
            "ERROR",
            "sanc.error",
            correlationId=correlation_id,
            code=code,
            severity=severity,
        )
        await self._publish(self._settings.error_topic, envelope)

    async def close(self) -> None:
        for sender in self._senders.values():
            try:  # pragma: no cover - network dependent
                await sender.close()
            except Exception:  # pragma: no cover
                pass
        if self._client is not None:
            try:  # pragma: no cover
                await self._client.close()
            except Exception:  # pragma: no cover
                pass
        if self._credential is not None:
            try:  # pragma: no cover
                await self._credential.close()
            except Exception:  # pragma: no cover
                pass
