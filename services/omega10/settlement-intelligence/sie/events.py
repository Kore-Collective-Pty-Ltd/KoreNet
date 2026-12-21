"""Event emission and error routing (NO_EVENT_NO_ACTION, NO_SILENT_FAILURES).

Every authoritative SIE output emits a structured JSON event to stdout (the
always-available durable record) and, when a Service Bus namespace is
configured, additionally publishes to the Azure Service Bus EVENT_SYSTEM.

Every caught error is logged and routed to the mapped Service Bus error topic
(`korenet-settlement-errors`) with correlationId + severity + component.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

_LOG = logging.getLogger("omega10.sie.events")
if not _LOG.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _LOG.addHandler(_handler)
    _LOG.setLevel(logging.INFO)

Severity = str  # "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventPublisher:
    """Publishes events and routes errors. Bus is best-effort; stdout is durable."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._event_sender = None
        self._error_sender = None
        self._client = None
        self._init_bus()

    def _init_bus(self) -> None:
        if not self._settings.service_bus_fqdn:
            return
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._client = ServiceBusClient(
                self._settings.service_bus_fqdn, DefaultAzureCredential()
            )
            self._event_sender = self._client.get_topic_sender(
                topic_name=self._settings.event_topic
            )
            self._error_sender = self._client.get_topic_sender(
                topic_name=self._settings.error_topic
            )
            self._log_raw(
                {
                    "korenet_event": {
                        "eventType": "sie.bus.connected",
                        "eventTopic": self._settings.event_topic,
                        "errorTopic": self._settings.error_topic,
                    }
                }
            )
        except Exception as exc:  # bus optional; never block startup
            self._log_raw(
                {
                    "korenet_event": {
                        "eventType": "sie.bus.unavailable",
                        "reason": str(exc),
                    }
                }
            )
            self._event_sender = None
            self._error_sender = None

    def _log_raw(self, obj: Dict[str, Any]) -> None:
        obj.setdefault("service", self._settings.service_name)
        obj.setdefault("version", self._settings.version)
        obj.setdefault("timestamp", _now_iso())
        _LOG.info(json.dumps(obj, default=str))

    # ---- authoritative events --------------------------------------------
    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: Severity = "LOW",
    ) -> None:
        """Emit an authoritative event (stdout always; bus best-effort)."""
        envelope = {
            "korenet_event": {
                "eventType": event_type,
                "correlationId": correlation_id,
                "severity": severity,
                "source": self._settings.service_name,
                "timestamp": _now_iso(),
                "data": data,
            }
        }
        self._log_raw(envelope)
        self._publish(
            self._event_sender, event_type, correlation_id, envelope, severity
        )

    # ---- error routing ----------------------------------------------------
    def route_error(
        self,
        correlation_id: str,
        error_code: str,
        message: str,
        severity: Severity = "HIGH",
        context: Optional[Dict[str, Any]] = None,
        causation_id: Optional[str] = None,
    ) -> None:
        """Log + publish an error to `korenet-settlement-errors`."""
        envelope = {
            "correlationId": correlation_id,
            "causationId": causation_id,
            "severity": severity,
            "topic": self._settings.error_topic,
            "source": self._settings.service_name,
            "component": self._settings.service_name,
            "timestamp": _now_iso(),
            "error": {
                "code": error_code,
                "message": message,
                "category": "settlement",
            },
            "context": context or {},
        }
        # Log at WARNING/ERROR level so it is never silently suppressed.
        _LOG.error(json.dumps({"korenet_error": envelope}, default=str))
        self._publish(
            self._error_sender, error_code, correlation_id, {"body": envelope}, severity
        )

    def _publish(
        self,
        sender: Any,
        subject: str,
        correlation_id: str,
        envelope: Dict[str, Any],
        severity: Severity,
    ) -> None:
        if sender is None:
            return
        try:
            from azure.servicebus import ServiceBusMessage

            body = envelope.get("body", envelope)
            msg = ServiceBusMessage(
                json.dumps(body, default=str),
                content_type="application/json",
                correlation_id=correlation_id,
                subject=subject,
                application_properties={
                    "severity": severity,
                    "source": self._settings.service_name,
                },
            )
            sender.send_messages(msg)
        except Exception as exc:  # never raise from the publish path
            self._log_raw(
                {
                    "korenet_event": {
                        "eventType": "sie.bus.publish_failed",
                        "subject": subject,
                        "correlationId": correlation_id,
                        "reason": str(exc),
                    }
                }
            )

    def close(self) -> None:
        for sender in (self._event_sender, self._error_sender):
            try:
                if sender is not None:
                    sender.close()
            except Exception:
                pass
        try:
            if self._client is not None:
                self._client.close()
        except Exception:
            pass
