"""Service Bus event publishing.

Emits the authoritative ``lin.report`` event on the configured event topic and
routes structured error envelopes to the infrastructure error topic. Publishing
is best-effort: a bus outage never propagates back to the caller. When the
Azure Service Bus SDK or namespace is unavailable, events are logged and
dropped rather than raised.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

_LOGGER = logging.getLogger("lin.events")

try:  # pragma: no cover - import guard exercised only when SDK is absent
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SDK_AVAILABLE = True
except Exception:  # pragma: no cover
    DefaultAzureCredential = None  # type: ignore[assignment]
    ServiceBusClient = None  # type: ignore[assignment]
    ServiceBusMessage = None  # type: ignore[assignment]
    _SDK_AVAILABLE = False

_REPORT_EVENT_TYPE = "lin.report"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventPublisher:
    """Publishes lineage events and error envelopes to Azure Service Bus."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None
        self._credential: Any = None
        self._init_bus()

    def _init_bus(self) -> None:
        if not self._settings.service_bus_fqdn or not _SDK_AVAILABLE:
            return
        try:  # pragma: no cover - depends on Azure runtime
            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
        except Exception as exc:  # pragma: no cover
            _LOGGER.warning("service bus init skipped: %s", exc)
            self._client = None
            self._credential = None

    def _publish(self, topic: str, envelope: Dict[str, Any]) -> None:
        body = json.dumps(envelope, default=str)
        if self._client is None:
            _LOGGER.info("event (bus disabled) topic=%s body=%s", topic, body)
            return
        try:  # pragma: no cover - depends on Azure runtime
            with self._client.get_topic_sender(topic_name=topic) as sender:
                message = ServiceBusMessage(
                    body,
                    content_type="application/json",
                    subject=str(envelope.get("eventType", "")),
                    correlation_id=str(envelope.get("correlationId", "")),
                )
                sender.send_messages(message)
        except Exception as exc:  # pragma: no cover
            _LOGGER.warning("event publish failed topic=%s: %s", topic, exc)

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: str = "LOW",
    ) -> None:
        envelope = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "severity": severity,
            "timestamp": _utcnow_iso(),
            "source": self._settings.service_name,
            "data": data,
        }
        self._publish(self._settings.event_topic, envelope)

    def route_error(
        self,
        error_code: str,
        message: str,
        correlation_id: str,
        severity: str = "HIGH",
        component: str = "lineage-intelligence",
        context: Optional[Dict[str, Any]] = None,
        causation_id: Optional[str] = None,
    ) -> None:
        envelope = {
            "eventType": f"lin.error.{error_code}",
            "correlationId": correlation_id,
            "causationId": causation_id or correlation_id,
            "severity": severity,
            "timestamp": _utcnow_iso(),
            "source": self._settings.service_name,
            "component": component,
            "errorCode": error_code,
            "error": {"code": error_code, "message": message},
            "context": context or {},
        }
        self._publish(self._settings.error_topic, envelope)

    def close(self) -> None:
        if self._client is not None:
            try:  # pragma: no cover - depends on Azure runtime
                self._client.close()
            except Exception as exc:  # pragma: no cover
                _LOGGER.warning("service bus close failed: %s", exc)
        if self._credential is not None:
            try:  # pragma: no cover - depends on Azure runtime
                self._credential.close()
            except Exception:  # pragma: no cover
                pass
        self._client = None
        self._credential = None


REPORT_EVENT_TYPE = _REPORT_EVENT_TYPE
