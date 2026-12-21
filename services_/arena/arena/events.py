"""Arena event emission — ``arena.*`` operational events to Service Bus.

Same fail-closed contract as the estate: FQDN+DefaultAzureCredential first,
connection string fallback, DISABLED when neither exists. Deterministic
message IDs make replays idempotent. Never claims delivery the broker
didn't accept.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger("arena.events")

TOPIC = os.environ.get("ARENA_EVENT_TOPIC", "arena.operations.events")

ARENA_EVENTS = frozenset({
    "arena.action.executed", "arena.action.proposed", "arena.action.approved",
    "arena.action.rejected", "arena.incident.opened", "arena.exception.escalated",
    "arena.bank-status.requested", "arena.sla.breach", "arena.slo.warning",
    "arena.infrastructure.error",
})


def message_id(event: str, key: str) -> str:
    return hashlib.sha256(f"arena|{event}|{key}".encode()).hexdigest()


class ArenaEvents:
    def __init__(self) -> None:
        self._client = None
        fqdn = os.environ.get("SERVICE_BUS_FQDN")
        conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING")
        try:
            if fqdn:
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient
                self._client = ServiceBusClient(fqdn, credential=DefaultAzureCredential())
            elif conn:
                from azure.servicebus import ServiceBusClient
                self._client = ServiceBusClient.from_connection_string(conn)
        except Exception as exc:  # pragma: no cover
            logger.error("arena event bus init failed: %s", exc)
        self._lock = threading.Lock()
        self._recent: Dict[str, Dict[str, Any]] = {}
        self._order = []

    @property
    def transport(self) -> str:
        return "SERVICE_BUS" if self._client else "DISABLED_FAIL_CLOSED"

    def emit(self, event_name: str, body: Dict[str, Any], *,
             idempotency_key: str, correlation_id: Optional[str]) -> Optional[str]:
        """Emit an arena.* event. Returns the message id on broker acceptance,
        else None (recorded locally with DELIVERY=UNAVAILABLE)."""
        if event_name not in ARENA_EVENTS:
            raise ValueError(f"{event_name} is not a catalogued arena event")
        mid = message_id(event_name, idempotency_key)
        envelope = {
            "eventType": event_name,
            "correlationId": correlation_id,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "source": "arena",
            **body,
        }
        rec = {"messageId": mid, "eventName": event_name,
               "correlationId": correlation_id, "status": "PENDING",
               "body": envelope}
        with self._lock:
            if mid in self._recent:
                return mid if self._recent[mid]["status"] == "DELIVERED" else None
            self._recent[mid] = rec
            self._order.append(mid)
        if self._client is None:
            rec["status"] = "TRANSPORT_UNAVAILABLE"
            logger.warning("arena event %s not delivered — transport unavailable", event_name)
            return None
        try:
            from azure.servicebus import ServiceBusMessage
            with self._client.get_topic_sender(TOPIC) as sender:
                sender.send_messages(ServiceBusMessage(
                    json.dumps(envelope, default=str),
                    message_id=mid, correlation_id=correlation_id,
                    subject=event_name))
            rec["status"] = "DELIVERED"
            return mid
        except Exception as exc:  # pragma: no cover
            rec["status"] = "BROKER_REJECTED"
            logger.error("arena event %s rejected by broker: %s", event_name, exc)
            return None

    def recent(self, limit: int = 100) -> list:
        with self._lock:
            return [self._recent[m] for m in reversed(self._order[-limit:])]
