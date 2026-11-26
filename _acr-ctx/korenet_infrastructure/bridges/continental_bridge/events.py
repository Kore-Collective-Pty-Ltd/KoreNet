"""Continental Bridge event outbox (bridge.* topics, §13).

Idempotent by deterministic message id; delivered over Service Bus when
``SERVICE_BUS_FQDN`` (managed identity) or ``SERVICE_BUS_CONNECTION_STRING``
is configured. Without transport the outbox holds events and reports
``DISABLED_FAIL_CLOSED`` — it never claims delivery.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, List

from .canonical import BridgeEvent

logger = logging.getLogger("KoreNet.ContinentalBridge.events")

BRIDGE_EVENTS = (
    "bridge.route.selected",
    "bridge.route.failed",
    "bridge.connector.degraded",
    "bridge.connector.restored",
)
TOPIC = os.environ.get("CONTINENTAL_BRIDGE_TOPIC", "bridge.events")


class BridgeOutbox:
    def __init__(self, max_records: int = 20_000):
        self._lock = threading.Lock()
        self._records: Dict[str, Dict[str, Any]] = {}
        self._max = max_records
        self._client = None
        try:
            if os.environ.get("SERVICE_BUS_FQDN"):
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient

                # An empty AZURE_CLIENT_SECRET makes the environment credential raise at construction.
                skip_env = bool(os.environ.get("AZURE_FEDERATED_TOKEN_FILE")) or not os.environ.get("AZURE_CLIENT_SECRET")
                credential = DefaultAzureCredential(exclude_environment_credential=skip_env)
                self._client = ServiceBusClient(os.environ["SERVICE_BUS_FQDN"], credential=credential)
            elif os.environ.get("SERVICE_BUS_CONNECTION_STRING"):
                from azure.servicebus import ServiceBusClient

                self._client = ServiceBusClient.from_connection_string(os.environ["SERVICE_BUS_CONNECTION_STRING"])
        except Exception as exc:  # pragma: no cover
            logger.error("bridge outbox transport init failed: %s", exc)

    @property
    def transport(self) -> str:
        return "SERVICE_BUS" if self._client else "DISABLED_FAIL_CLOSED"

    def enqueue(self, event: BridgeEvent) -> bool:
        if event.event_type not in BRIDGE_EVENTS:
            raise ValueError(f"{event.event_type} is not a catalogued bridge event")
        mid = event.message_id()
        with self._lock:
            if mid in self._records:
                return False
            if len(self._records) >= self._max:
                raise RuntimeError("bridge outbox full — fail closed")
            self._records[mid] = {"messageId": mid, "event": event.to_dict(), "status": "PENDING", "attempts": 0}
        return True

    def pending(self) -> List[Dict[str, Any]]:
        return [r for r in self._records.values() if r["status"] == "PENDING"]

    def flush(self, limit: int = 500) -> Dict[str, Any]:
        if not self._client:
            return {"delivered": 0, "pending": len(self.pending()), "transport": self.transport}
        from azure.servicebus import ServiceBusMessage

        delivered = 0
        with self._client.get_topic_sender(TOPIC) as sender:
            for rec in self.pending()[:limit]:
                rec["attempts"] += 1
                ev = rec["event"]
                try:
                    sender.send_messages(ServiceBusMessage(json.dumps(ev, default=str), message_id=rec["messageId"],
                                                           correlation_id=ev["correlation_id"], subject=ev["event_type"]))
                    rec["status"] = "DELIVERED"
                    delivered += 1
                except Exception as exc:  # pragma: no cover
                    rec["lastError"] = str(exc)[:300]
                    if rec["attempts"] >= 10:
                        rec["status"] = "DEAD_LETTERED"
        return {"delivered": delivered, "pending": len(self.pending()), "transport": self.transport}

    def stats(self) -> Dict[str, Any]:
        by: Dict[str, int] = {}
        for r in self._records.values():
            by[r["status"]] = by.get(r["status"], 0) + 1
        return {"transport": self.transport, "records": len(self._records), "byStatus": by, "topic": TOPIC}
