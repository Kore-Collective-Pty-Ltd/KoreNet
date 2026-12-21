"""Structured events + Azure Service Bus publishing with error routing.

All errors route to `korenet-infrastructure-errors`. Publishing is best-effort
but never silent: a failure to publish is itself logged as structured JSON.
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from typing import Any, Dict, Optional

from .config import Settings

_LOG = logging.getLogger("omega10.pom.events")
if not _LOG.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _LOG.addHandler(_handler)
    _LOG.setLevel(logging.INFO)


class EventPublisher:
    """Publishes structured events to Service Bus topics (lazy-initialised)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any = None
        self._senders: Dict[str, Any] = {}
        self._init_attempted = False

    def _ensure_client(self) -> None:
        if self._init_attempted:
            return
        self._init_attempted = True
        if not self._settings.service_bus_fqdn:
            return
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            credential = DefaultAzureCredential()
            self._client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=credential,
            )
        except Exception as exc:  # pragma: no cover - infra dependent
            self._client = None
            self._log_raw(
                {
                    "level": "ERROR",
                    "event": "service_bus_init_failed",
                    "error": str(exc),
                }
            )

    def _sender(self, topic: str) -> Any:
        if self._client is None:
            return None
        sender = self._senders.get(topic)
        if sender is None:
            sender = self._client.get_topic_sender(topic_name=topic)
            self._senders[topic] = sender
        return sender

    def _log_raw(self, record: Dict[str, Any]) -> None:
        record.setdefault("service", self._settings.service_name)
        record.setdefault("version", self._settings.version)
        record.setdefault("timestamp", _now_iso())
        _LOG.info(json.dumps(record, default=str))

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        data: Dict[str, Any],
        severity: str = "INFO",
    ) -> None:
        envelope = {
            "schema": "korenet_event",
            "eventType": event_type,
            "correlationId": correlation_id,
            "severity": severity,
            "source": self._settings.service_name,
            "timestampUtc": _now_iso(),
            "data": data,
        }
        self._log_raw({"level": "INFO", "event": event_type, **envelope})
        self._publish(self._settings.event_topic, envelope, correlation_id)

    def route_error(
        self,
        correlation_id: str,
        error_code: str,
        message: str,
        severity: str = "HIGH",
        context: Optional[Dict[str, Any]] = None,
        causation_id: Optional[str] = None,
    ) -> None:
        envelope = {
            "schema": "korenet_error",
            "correlationId": correlation_id,
            "causationId": causation_id or correlation_id,
            "severity": severity,
            "component": self._settings.service_name,
            "source": self._settings.service_name,
            "timestampUtc": _now_iso(),
            "error": {
                "code": error_code,
                "message": message,
                "category": "infrastructure",
            },
            "context": context or {},
        }
        self._log_raw(
            {
                "level": "ERROR",
                "event": "error_routed",
                "errorCode": error_code,
                **envelope,
            }
        )
        self._publish(self._settings.error_topic, envelope, correlation_id)

    def _publish(
        self, topic: str, envelope: Dict[str, Any], correlation_id: str
    ) -> None:
        self._ensure_client()
        sender = self._sender(topic)
        if sender is None:
            return
        try:
            from azure.servicebus import ServiceBusMessage

            message = ServiceBusMessage(
                json.dumps(envelope, default=str),
                content_type="application/json",
                correlation_id=correlation_id,
                subject=str(envelope.get("eventType") or envelope.get("schema")),
            )
            sender.send_messages(message)
        except Exception as exc:  # pragma: no cover - infra dependent
            self._log_raw(
                {
                    "level": "ERROR",
                    "event": "service_bus_publish_failed",
                    "topic": topic,
                    "error": str(exc),
                }
            )

    def close(self) -> None:
        for sender in self._senders.values():
            try:
                sender.close()
            except Exception:  # pragma: no cover - best effort
                pass
        if self._client is not None:
            try:
                self._client.close()
            except Exception:  # pragma: no cover - best effort
                pass


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _new_id() -> str:
    return str(uuid.uuid4())
