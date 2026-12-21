"""EventBus (Azure Service Bus) monitor + error routing.

Two responsibilities:
  1. **Monitor** — non-destructively *peek* the configured topics so the UI can
     show every event emitted on / received by the KoreNet EventBus in real time.
  2. **Error routing** — publish a structured error envelope to the mapped topic
     (payment / settlement / compliance / infrastructure / vault) per doctrine.

Auth: a Service Bus connection string when provided, else the namespace FQDN with
``DefaultAzureCredential`` (Workload Identity in-cluster). Peeking requires a
subscription per topic; the subscription name is configurable and must exist.
Fail-open on monitor (an unreachable bus yields no events, never a crash);
fail-loud on publish (the caller logs the failure).
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

from azure.identity.aio import DefaultAzureCredential
from azure.servicebus import ServiceBusMessage, TransportType
from azure.servicebus.aio import ServiceBusClient

from .config import Settings
from .logging_utils import get_correlation_id, get_logger, log

_LOG = get_logger("eventbus")


def _normalize(topic: str, msg) -> dict:
    body = msg.body
    if isinstance(body, (bytes, bytearray)):
        text = bytes(body).decode("utf-8", "replace")
    elif hasattr(body, "__iter__") and not isinstance(body, str):
        try:
            text = b"".join(bytes(p) for p in body).decode("utf-8", "replace")
        except (TypeError, ValueError):
            text = str(body)
    else:
        text = str(body)
    parsed: object
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        parsed = text
    return {
        "topic": topic,
        "messageId": getattr(msg, "message_id", None),
        "correlationId": getattr(msg, "correlation_id", None),
        "subject": getattr(msg, "subject", None),
        "enqueuedTime": (
            msg.enqueued_time_utc.isoformat()
            if getattr(msg, "enqueued_time_utc", None)
            else None
        ),
        "sequenceNumber": getattr(msg, "sequence_number", None),
        "body": parsed,
    }


class EventBusClient:
    def __init__(self, settings: Settings) -> None:
        self._s = settings
        self._credential: DefaultAzureCredential | None = None

    def configured(self) -> bool:
        return bool(
            self._s.servicebus_connection_string or self._s.servicebus_namespace_fqdn
        )

    def _client(self) -> ServiceBusClient:
        s = self._s
        # AMQP-over-WebSockets (port 443) so the client works in AKS clusters
        # whose egress policy blocks the native Service Bus AMQP port (5671).
        # 443 is already reachable (all MCP surfaces are HTTPS); uses aiohttp.
        if s.servicebus_connection_string:
            return ServiceBusClient.from_connection_string(
                s.servicebus_connection_string,
                transport_type=TransportType.AmqpOverWebsocket,
            )
        if not s.servicebus_namespace_fqdn:
            raise RuntimeError(
                "EventBus not configured: set SERVICEBUS_CONNECTION_STRING or SERVICE_BUS_NAMESPACE_FQDN"
            )
        self._credential = self._credential or DefaultAzureCredential()
        return ServiceBusClient(
            fully_qualified_namespace=s.servicebus_namespace_fqdn,
            credential=self._credential,
            transport_type=TransportType.AmqpOverWebsocket,
        )

    async def aclose(self) -> None:
        """Close the cached credential's underlying aiohttp session (shutdown hook)."""
        if self._credential is not None:
            try:
                await self._credential.close()
            except Exception as exc:  # noqa: BLE001 - best-effort shutdown
                log(
                    _LOG,
                    logging.WARNING,
                    "eventbus credential close failed",
                    error=str(exc),
                )
            finally:
                self._credential = None

    async def _peek_topic(
        self, client: ServiceBusClient, topic: str, max_per_topic: int
    ) -> list[dict]:
        try:
            receiver = client.get_subscription_receiver(
                topic_name=topic, subscription_name=self._s.eventbus_subscription
            )
            async with receiver:
                peeked = await receiver.peek_messages(max_message_count=max_per_topic)
                return [_normalize(topic, msg) for msg in peeked]
        except Exception as exc:  # noqa: BLE001 - per-topic isolation
            log(
                _LOG,
                logging.WARNING,
                "eventbus peek topic failed",
                topic=topic,
                error=str(exc),
            )
            return []

    async def peek_all(self, max_per_topic: int = 20) -> list[dict]:
        """Peek (non-destructive) up to ``max_per_topic`` messages per topic.

        Topics are peeked concurrently so total latency tracks the slowest
        single topic rather than the sum of all topics.
        """
        if not self.configured():
            return []
        s = self._s
        events: list[dict] = []
        try:
            async with self._client() as client:
                results = await asyncio.gather(
                    *(
                        self._peek_topic(client, topic, max_per_topic)
                        for topic in s.eventbus_topics
                    )
                )
            for batch in results:
                events.extend(batch)
        except Exception as exc:  # noqa: BLE001 - monitor is fail-open
            log(
                _LOG,
                logging.WARNING,
                "eventbus monitor failed (fail-open)",
                error=str(exc),
            )
            return events
        events.sort(key=lambda e: e.get("enqueuedTime") or "", reverse=True)
        return events

    async def publish_error(
        self,
        category: str,
        error: dict,
        context: dict | None = None,
        severity: str = "HIGH",
        correlation_id: str | None = None,
    ) -> dict:
        """Publish a structured error envelope to the mapped topic."""
        s = self._s
        topic = s.error_topic_map.get(category, "korenet-infrastructure-errors")
        envelope = {
            "correlationId": correlation_id or get_correlation_id(),
            "severity": severity,
            "topic": topic,
            "source": "chat-gateway",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": error,
            "context": context or {},
        }
        if not self.configured():
            log(
                _LOG,
                logging.ERROR,
                "eventbus not configured; error not published",
                **envelope,
            )
            return {
                "published": False,
                "reason": "not-configured",
                "envelope": envelope,
            }
        try:
            async with self._client() as client:
                sender = client.get_topic_sender(topic_name=topic)
                async with sender:
                    msg = ServiceBusMessage(
                        json.dumps(envelope),
                        subject=error.get("code", "chat-gateway-error"),
                        correlation_id=envelope["correlationId"],
                        content_type="application/json",
                    )
                    await sender.send_messages(msg)
            return {
                "published": True,
                "topic": topic,
                "correlationId": envelope["correlationId"],
            }
        except Exception as exc:  # noqa: BLE001 - surface, never swallow
            log(
                _LOG,
                logging.ERROR,
                "eventbus publish failed",
                topic=topic,
                error=str(exc),
            )
            return {"published": False, "reason": str(exc), "envelope": envelope}

    async def publish_event(
        self,
        trigger_id: str,
        payload: dict,
        correlation_id: str | None = None,
        topic: str = "korenet-krpt-events",
    ) -> dict:
        """Publish a canonical KRPT.* trigger event (KRPT.CHAT.*/KRPT.AI.* etc.).

        Distinct from publish_error: these are domain events on the canonical
        trigger taxonomy (config/krpt/canonical-trigger-catalog.json), not
        error envelopes. Fail-open — an unreachable bus is logged, never raised
        into the request path.
        """
        envelope = {
            "triggerId": trigger_id,
            "correlationId": correlation_id or get_correlation_id(),
            "source": "chat-gateway",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        if not self.configured():
            log(
                _LOG,
                logging.INFO,
                "eventbus not configured; event dropped",
                trigger=trigger_id,
            )
            return {"published": False, "reason": "not-configured"}
        try:
            async with self._client() as client:
                sender = client.get_topic_sender(topic_name=topic)
                async with sender:
                    msg = ServiceBusMessage(
                        json.dumps(envelope),
                        subject=trigger_id,
                        correlation_id=envelope["correlationId"],
                        content_type="application/json",
                    )
                    await sender.send_messages(msg)
            return {
                "published": True,
                "topic": topic,
                "correlationId": envelope["correlationId"],
            }
        except Exception as exc:  # noqa: BLE001 - event publish is fail-open
            log(
                _LOG,
                logging.WARNING,
                "eventbus event publish failed",
                trigger=trigger_id,
                error=str(exc),
            )
            return {"published": False, "reason": str(exc)}
