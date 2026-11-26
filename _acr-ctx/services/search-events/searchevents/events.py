"""EventBus emission for search events.

Publishes each envelope to the search-events topic AND the audit-events topic
(best-effort). Publishing never raises into the request path: a bus outage
degrades to a structured audit log (itself an auditable record) so no search
activity is silently lost. No secrets are logged.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict

_LOG = logging.getLogger("searchevents.events")


class SearchEventPublisher:
    """Publishes search events to Service Bus (fail-open on transport)."""

    def __init__(self, search_topic: str, audit_topic: str, service_bus_fqdn: str = ""):
        self._search_topic = search_topic
        self._audit_topic = audit_topic
        self._fqdn = service_bus_fqdn
        self._client = None  # lazily created; kept out of the hot path

    def publish(self, envelope: Dict[str, Any]) -> bool:
        """Emit one envelope to the search + audit topics. Returns True if sent."""
        body = json.dumps(envelope, default=str)
        if not self._fqdn:
            # Not wired to a bus (shadow/dev): the structured log IS the record.
            _LOG.info(body)
            return False
        sent = False
        for topic in (self._search_topic, self._audit_topic):
            try:
                self._send(topic, body, subject=envelope["event"])
                sent = True
            except Exception as exc:  # pragma: no cover - transport failure path
                _LOG.error(
                    json.dumps(
                        {
                            "source": "search-events",
                            "severity": "HIGH",
                            "topic": "korenet-infrastructure-errors",
                            "correlationId": envelope.get("correlationId"),
                            "error": {
                                "code": "SEARCH_EVENT_PUBLISH_FAILED",
                                "message": str(exc),
                                "targetTopic": topic,
                            },
                        },
                        default=str,
                    )
                )
        return sent

    def _send(self, topic: str, body: str, subject: str) -> None:  # pragma: no cover
        if self._client is None:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._client = ServiceBusClient(self._fqdn, DefaultAzureCredential())
        from azure.servicebus import ServiceBusMessage

        with self._client.get_topic_sender(topic) as sender:
            sender.send_messages(ServiceBusMessage(body, subject=subject))
