"""Event emission and error routing (NO_EVENT_NO_ACTION, NO_SILENT_FAILURES).

KYC is a compliance-domain service, so routed errors default to the
``korenet-compliance-errors`` topic.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

_LOG = logging.getLogger("omega30.kyc.events")
if not _LOG.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _LOG.addHandler(_handler)
    _LOG.setLevel(logging.INFO)

Severity = str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventPublisher:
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
                        "eventType": "kyc.bus.connected",
                        "eventTopic": self._settings.event_topic,
                        "errorTopic": self._settings.error_topic,
                    }
                }
            )
        except Exception as exc:
            self._log_raw(
                {
                    "korenet_event": {
                        "eventType": "kyc.bus.unavailable",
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

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: Severity = "LOW",
    ) -> None:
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

    def route_error(
        self,
        correlation_id: str,
        error_code: str,
        message: str,
        severity: Severity = "HIGH",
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
            "timestamp": _now_iso(),
            "error": {
                "code": error_code,
                "message": message,
                "category": "compliance",
            },
            "context": context or {},
        }
        _LOG.error(json.dumps({"korenet_error": envelope}, default=str))
        self._notify_teams(error_code, severity, correlation_id, message)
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
        except Exception as exc:
            self._log_raw(
                {
                    "korenet_event": {
                        "eventType": "kyc.bus.publish_failed",
                        "subject": subject,
                        "correlationId": correlation_id,
                        "reason": str(exc),
                    }
                }
            )

    def _notify_teams(
        self,
        code: str,
        severity: "Severity",
        correlation_id: str,
        message: str,
    ) -> None:
        """Best-effort Teams alert on routed errors (fail-open).

        Posts an Adaptive Card to the configured Teams webhook. No-op when
        ``teams_webhook_url`` is unset; a webhook failure never raises so the
        authoritative error path (log + Service Bus) is never blocked.
        """
        url = getattr(self._settings, "teams_webhook_url", "") or ""
        if not url:
            return
        try:
            import urllib.request

            body = [
                {
                    "type": "TextBlock",
                    "text": f"{self._settings.service_name}: {code}",
                    "weight": "bolder",
                    "size": "medium",
                },
                {"type": "TextBlock", "text": f"severity: {severity}", "wrap": True},
                {"type": "TextBlock", "text": f"message: {message}", "wrap": True},
                {
                    "type": "TextBlock",
                    "text": f"correlationId: {correlation_id}",
                    "isSubtle": True,
                    "spacing": "small",
                },
            ]
            payload = {
                "type": "message",
                "attachments": [
                    {
                        "contentType": "application/vnd.microsoft.card.adaptive",
                        "content": {
                            "type": "AdaptiveCard",
                            "version": "1.4",
                            "body": body,
                        },
                    }
                ],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            urllib.request.urlopen(req, timeout=6).close()
        except Exception:  # noqa: BLE001 - best-effort alert, never blocks
            pass

    def close(self) -> None:
        try:
            if self._event_sender is not None:
                self._event_sender.close()
            if self._error_sender is not None:
                self._error_sender.close()
            if self._client is not None:
                self._client.close()
        except Exception:
            pass
