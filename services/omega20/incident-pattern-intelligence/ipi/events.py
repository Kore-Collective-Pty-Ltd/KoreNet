"""Azure Service Bus event publishing.

Emits the authoritative ``ipi.report`` event to the ``sentinel-events`` topic and routes
every caught error to ``korenet-infrastructure-errors``. Publishing is best-effort and
guarded: a Service Bus outage or a missing SDK never crashes the request path — it is
logged (``omega20.ipi.bus.*``) and the API still returns its result.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings
from .security import new_correlation_id

logger = logging.getLogger("omega20.ipi.events")

try:  # pragma: no cover - import guard
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SERVICEBUS_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    DefaultAzureCredential = None  # type: ignore[assignment]
    ServiceBusClient = None  # type: ignore[assignment]
    ServiceBusMessage = None  # type: ignore[assignment]
    _SERVICEBUS_AVAILABLE = False


class EventPublisher:
    """Guarded Service Bus publisher."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None
        self._credential = None
        self._senders: Dict[str, Any] = {}
        self._connect()

    def _connect(self) -> None:
        if not _SERVICEBUS_AVAILABLE:
            logger.info("omega20.ipi.bus.unavailable sdk-not-installed")
            return
        if not self._settings.service_bus_fqdn:
            logger.info("omega20.ipi.bus.unavailable no-fqdn-configured")
            return
        try:
            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
            logger.info(
                "omega20.ipi.bus.connected fqdn=%s", self._settings.service_bus_fqdn
            )
        except Exception as exc:  # pragma: no cover - depends on cloud env
            self._client = None
            logger.warning("omega20.ipi.bus.unavailable connect-failed=%s", exc)

    @property
    def connected(self) -> bool:
        return self._client is not None

    def _sender(self, topic: str):
        if self._client is None:
            return None
        sender = self._senders.get(topic)
        if sender is None:
            sender = self._client.get_topic_sender(topic_name=topic)
            self._senders[topic] = sender
        return sender

    def _publish(self, topic: str, envelope: Dict[str, Any]) -> None:
        if self._client is None:
            logger.info(
                "omega20.ipi.bus.publish_skipped topic=%s correlationId=%s",
                topic,
                envelope.get("correlationId"),
            )
            return
        try:
            sender = self._sender(topic)
            if sender is None:
                return
            message = ServiceBusMessage(
                json.dumps(envelope, default=str),
                content_type="application/json",
                correlation_id=str(envelope.get("correlationId", "")),
            )
            sender.send_messages(message)
        except Exception as exc:  # pragma: no cover - depends on cloud env
            logger.warning(
                "omega20.ipi.bus.publish_failed topic=%s error=%s", topic, exc
            )

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: str = "LOW",
    ) -> None:
        envelope = {
            "correlationId": correlation_id,
            "severity": severity,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": self._settings.service_name,
            "eventType": event_type,
            "data": data,
        }
        self._publish(self._settings.event_topic, envelope)

    def route_error(
        self,
        correlation_id: str,
        code: str,
        message: str,
        severity: str = "MEDIUM",
        context: Optional[Dict[str, Any]] = None,
        causation_id: Optional[str] = None,
    ) -> None:
        envelope = {
            "correlationId": correlation_id,
            "causationId": causation_id or new_correlation_id(),
            "severity": severity,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": self._settings.service_name,
            "error": {
                "code": code,
                "message": message,
                "category": "infrastructure",
            },
            "context": context or {},
        }
        self._publish(self._settings.error_topic, envelope)

    def close(self) -> None:
        for sender in self._senders.values():
            try:
                sender.close()
            except Exception:  # pragma: no cover - best effort
                pass
        self._senders.clear()
        if self._client is not None:
            try:
                self._client.close()
            except Exception:  # pragma: no cover - best effort
                pass
            self._client = None
        if self._credential is not None:
            try:
                self._credential.close()
            except Exception:  # pragma: no cover - best effort
                pass
            self._credential = None
