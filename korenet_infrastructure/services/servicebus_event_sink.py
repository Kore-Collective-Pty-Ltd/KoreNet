"""Lazy Service Bus sink for audited control-plane events.

NEXUS/VectorMesh services always keep their primary state transition local and
fail-closed. This sink carries only events that already declare an audit topic
(compliance/infrastructure routing). It is lazy so importing routers never
opens a network connection, and it is optional so dev/test in-memory mode keeps
working without Service Bus configuration.
"""

from __future__ import annotations

import json
import os
import threading
from functools import lru_cache
from typing import Any, Callable, Dict, Optional


class ServiceBusEventSink:
    """Publish audited events to their declared Service Bus topic."""

    def __init__(
        self,
        *,
        connection_string: Optional[str] = None,
        namespace: Optional[str] = None,
        client_factory: Optional[Callable[[], Any]] = None,
    ) -> None:
        self._connection_string = (connection_string or "").strip() or None
        self._namespace = (namespace or "").strip() or None
        self._client_factory = client_factory
        self._client: Optional[Any] = None
        self._senders: Dict[str, Any] = {}
        self._lock = threading.RLock()

    def _get_client(self) -> Any:
        with self._lock:
            if self._client is not None:
                return self._client
            if self._client_factory is not None:
                self._client = self._client_factory()
                return self._client
            from azure.servicebus import ServiceBusClient  # type: ignore

            if self._connection_string:
                self._client = ServiceBusClient.from_connection_string(
                    self._connection_string
                )
                return self._client
            if self._namespace:
                from azure.identity import DefaultAzureCredential  # type: ignore

                self._client = ServiceBusClient(
                    self._namespace, credential=DefaultAzureCredential()
                )
                return self._client
        raise RuntimeError("Service Bus event sink is not configured")

    def _sender(self, topic: str) -> Any:
        with self._lock:
            sender = self._senders.get(topic)
            if sender is None:
                sender = self._get_client().get_topic_sender(topic)
                self._senders[topic] = sender
            return sender

    def __call__(self, event: Dict[str, Any]) -> None:
        topic = (event.get("auditTopic") or "").strip()
        if not topic:
            return
        from azure.servicebus import ServiceBusMessage  # type: ignore

        body = json.dumps(event, separators=(",", ":"), default=str)
        message = ServiceBusMessage(
            body,
            subject=str(event.get("eventType") or "korenet.event"),
            correlation_id=str(event.get("correlationId") or ""),
        )
        self._sender(topic).send_messages(message)


@lru_cache(maxsize=1)
def get_servicebus_event_sink() -> Optional[ServiceBusEventSink]:
    """Shared optional sink for module-level service singletons."""
    connection_string = (
        os.getenv("SERVICE_BUS_CONNECTION_STRING")
        or os.getenv("SERVICEBUS_CONNECTION_STRING")
        or ""
    ).strip()
    namespace = (
        os.getenv("SERVICE_BUS_FULLY_QUALIFIED_NAMESPACE")
        or os.getenv("SERVICE_BUS_NAMESPACE")
        or ""
    ).strip()
    if not connection_string and not namespace:
        return None
    return ServiceBusEventSink(
        connection_string=connection_string or None,
        namespace=namespace or None,
    )
