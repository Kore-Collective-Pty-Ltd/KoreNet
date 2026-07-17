"""Service Bus event publishing.

Emits the authoritative ``obs.report`` event to the configured topic and routes
error envelopes to ``korenet-infrastructure-errors``. Bus connectivity is
best-effort: if the namespace is not configured or the client cannot be built, the
service logs the condition and continues (the HTTP response is still returned). No
error is ever silently swallowed — a failed publish logs at WARNING with the
correlation id.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

_LOG = logging.getLogger("omega20.obs.events")

try:  # pragma: no cover - import guard exercised only when SDK absent
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SDK_AVAILABLE = True
except ImportError:  # pragma: no cover
    DefaultAzureCredential = None  # type: ignore[assignment]
    ServiceBusClient = None  # type: ignore[assignment]
    ServiceBusMessage = None  # type: ignore[assignment]
    _SDK_AVAILABLE = False


class EventPublisher:
    """Publishes coverage events and error envelopes to Azure Service Bus."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Optional[Any] = None
        self._credential: Optional[Any] = None
        self._senders: Dict[str, Any] = {}
        self._init_bus()

    def _init_bus(self) -> None:
        if not self._settings.service_bus_fqdn:
            _LOG.info(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.unavailable",
                        "reason": "SERVICE_BUS_NAMESPACE_FQDN not configured",
                    }
                )
            )
            return
        if not _SDK_AVAILABLE:
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.unavailable",
                        "reason": "azure-servicebus SDK not installed",
                    }
                )
            )
            return
        try:
            self._credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=self._credential,
            )
            _LOG.info(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.connected",
                        "namespace": self._settings.service_bus_fqdn,
                        "eventTopic": self._settings.event_topic,
                        "errorTopic": self._settings.error_topic,
                    }
                )
            )
        except Exception as exc:  # noqa: BLE001 - log and degrade, never crash
            self._client = None
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.unavailable",
                        "reason": f"{type(exc).__name__}: {exc}",
                    }
                )
            )

    def _sender(self, topic: str) -> Optional[Any]:
        if self._client is None:
            return None
        sender = self._senders.get(topic)
        if sender is None:
            sender = self._client.get_topic_sender(topic_name=topic)
            self._senders[topic] = sender
        return sender

    def _publish(
        self,
        topic: str,
        subject: str,
        correlation_id: str,
        envelope: Dict[str, Any],
    ) -> None:
        sender = self._sender(topic)
        if sender is None:
            _LOG.info(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.publish_skipped",
                        "reason": "bus not connected",
                        "subject": subject,
                        "correlationId": correlation_id,
                    }
                )
            )
            return
        try:
            message = ServiceBusMessage(
                json.dumps(envelope, default=str),
                content_type="application/json",
                correlation_id=correlation_id,
                subject=subject,
                application_properties={
                    "source": self._settings.service_name,
                    "eventType": subject,
                },
            )
            sender.send_messages(message)
        except Exception as exc:  # noqa: BLE001 - log, never crash the request path
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.bus.publish_failed",
                        "topic": topic,
                        "subject": subject,
                        "correlationId": correlation_id,
                        "reason": f"{type(exc).__name__}: {exc}",
                    }
                )
            )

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
        self._publish(
            self._settings.event_topic, event_type, correlation_id, envelope
        )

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
            "causationId": causation_id,
            "severity": severity,
            "topic": self._settings.error_topic,
            "source": self._settings.service_name,
            "component": self._settings.service_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {
                "code": code,
                "message": message,
                "category": "infrastructure",
            },
            "context": context or {},
        }
        self._publish(
            self._settings.error_topic,
            f"obs.error.{code}",
            correlation_id,
            envelope,
        )

    def close(self) -> None:
        for sender in self._senders.values():
            try:
                sender.close()
            except Exception:  # noqa: BLE001
                pass
        self._senders.clear()
        if self._client is not None:
            try:
                self._client.close()
            except Exception:  # noqa: BLE001
                pass
            self._client = None
        if self._credential is not None:
            try:
                self._credential.close()
            except Exception:  # noqa: BLE001
                pass
            self._credential = None
