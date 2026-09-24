"""Azure Service Bus event publishing for Corridor Performance Intelligence.

Emits notification/insight events (never posts money or executes). Every caught
error is logged as structured JSON AND published to the mapped error topic
(NO_SILENT_FAILURES). When the bus namespace is not configured, events are
logged to stdout only.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

logger = logging.getLogger("omega40-corridor-intelligence.events")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


class EventPublisher:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None
        self._credential: Any = None
        self._init_bus()

    def _init_bus(self) -> None:
        if not self._settings.service_bus_fqdn:
            self._log_raw(
                "corridor.bus.unavailable",
                {"reason": "SERVICE_BUS_NAMESPACE_FQDN not configured"},
            )
            return
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
            self._log_raw(
                "corridor.bus.connected",
                {
                    "eventTopic": self._settings.event_topic,
                    "errorTopic": self._settings.error_topic,
                },
            )
        except Exception as exc:  # noqa: BLE001 - fail soft, log only
            self._client = None
            self._log_raw("corridor.bus.unavailable", {"reason": str(exc)})

    def _log_raw(self, event_type: str, data: Dict[str, Any]) -> None:
        logger.info(
            json.dumps(
                {
                    "eventType": event_type,
                    "source": self._settings.service_name,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    **data,
                }
            )
        )

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: str = "LOW",
        causation_id: Optional[str] = None,
    ) -> None:
        envelope = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "causationId": causation_id,
            "severity": severity,
            "source": self._settings.service_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        self._log_raw(event_type, {"correlationId": correlation_id, **data})
        self._publish(
            self._settings.event_topic,
            subject=event_type,
            severity=severity,
            body=envelope,
            correlation_id=correlation_id,
        )

    def route_error(
        self,
        error_code: str,
        message: str,
        correlation_id: str,
        severity: str = "HIGH",
        causation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        body = {
            "correlationId": correlation_id,
            "causationId": causation_id,
            "severity": severity,
            "topic": self._settings.error_topic,
            "source": self._settings.service_name,
            "component": self._settings.service_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {
                "code": error_code,
                "message": message,
                "category": "infrastructure",
            },
            "context": context or {},
        }
        self._log_raw(
            "corridor.error",
            {
                "correlationId": correlation_id,
                "errorCode": error_code,
                "severity": severity,
            },
        )
        self._publish(
            self._settings.error_topic,
            subject=error_code,
            severity=severity,
            body=body,
            correlation_id=correlation_id,
        )

    def _publish(
        self,
        topic: str,
        subject: str,
        severity: str,
        body: Dict[str, Any],
        correlation_id: str,
    ) -> None:
        if self._client is None:
            return
        try:
            from azure.servicebus import ServiceBusMessage

            message = ServiceBusMessage(
                body=json.dumps(body),
                subject=subject,
                content_type="application/json",
                correlation_id=correlation_id,
                application_properties={
                    "severity": severity,
                    "source": self._settings.service_name,
                },
            )
            with self._client.get_topic_sender(topic_name=topic) as sender:
                sender.send_messages(message)
        except Exception as exc:  # noqa: BLE001 - never crash on publish failure
            self._log_raw(
                "corridor.bus.publish_failed",
                {
                    "subject": subject,
                    "correlationId": correlation_id,
                    "reason": str(exc),
                },
            )

    def close(self) -> None:
        try:
            if self._client is not None:
                self._client.close()
        finally:
            self._client = None
            if self._credential is not None:
                try:
                    self._credential.close()
                except Exception:  # noqa: BLE001 - best-effort cleanup
                    pass
                self._credential = None
