"""Azure Service Bus event publishing.

Emits the authoritative ``dr.report`` event to the domain topic and routes structured
errors to the infrastructure error topic. Bus failures are logged but never crash the
request path — observability must degrade gracefully, never fail the caller.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

logger = logging.getLogger("dr.events")

try:  # pragma: no cover - import guard exercised only when SDK is absent
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SDK_AVAILABLE = True
except ImportError:  # pragma: no cover
    DefaultAzureCredential = None  # type: ignore[assignment]
    ServiceBusClient = None  # type: ignore[assignment]
    ServiceBusMessage = None  # type: ignore[assignment]
    _SDK_AVAILABLE = False


class EventPublisher:
    """Publishes domain events and routes errors to Service Bus."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None
        self._credential: Any = None

    def _init_bus(self) -> bool:
        if self._client is not None:
            return True
        if not _SDK_AVAILABLE:
            logger.info("Service Bus SDK unavailable; events will be skipped.")
            return False
        if not self._settings.service_bus_fqdn:
            logger.info("Service Bus namespace not configured; events will be skipped.")
            return False
        try:
            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
            return True
        except Exception as exc:  # noqa: BLE001 - never crash the caller
            logger.warning("Failed to initialise Service Bus client: %s", exc)
            self._client = None
            return False

    def _sender(self, topic: str):
        return self._client.get_topic_sender(topic_name=topic)

    def _publish(self, topic: str, envelope: Dict[str, Any], subject: str) -> None:
        if not self._init_bus():
            return
        try:
            message = ServiceBusMessage(
                json.dumps(envelope, default=str),
                content_type="application/json",
                subject=subject,
                correlation_id=envelope.get("correlationId"),
            )
            with self._sender(topic) as sender:
                sender.send_messages(message)
        except Exception as exc:  # noqa: BLE001 - bus failures never crash the caller
            logger.warning("Failed to publish '%s' to '%s': %s", subject, topic, exc)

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
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": self._settings.service_name,
            "data": data,
        }
        self._publish(self._settings.event_topic, envelope, subject=event_type)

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
            "eventType": f"dr.error.{code.lower()}",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "severity": severity,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": self._settings.service_name,
            "component": self._settings.service_name,
            "errorCode": code,
            "error": {"code": code, "message": message},
            "context": context or {},
        }
        self._publish(
            self._settings.error_topic, envelope, subject=f"dr.error.{code.lower()}"
        )

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Error closing Service Bus client: %s", exc)
            finally:
                self._client = None
        if self._credential is not None:
            try:
                self._credential.close()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Error closing credential: %s", exc)
            finally:
                self._credential = None
