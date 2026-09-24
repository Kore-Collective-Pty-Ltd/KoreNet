"""Azure Service Bus event publisher for launch lifecycle events."""

from __future__ import annotations

import json
import os
from typing import Optional

import structlog

from .models import LaunchEvent

logger = structlog.get_logger()


class EventPublisher:
    """Publishes launch lifecycle events to Azure Service Bus."""

    def __init__(self, connection_string: Optional[str] = None, topic: str = "korenet-infrastructure-errors"):
        self._connection_string = connection_string or os.getenv(
            "SERVICEBUS_CONNECTION_STRING",
            os.getenv("ConnectionStrings__ServiceBus", ""),
        )
        self._topic = topic
        self._sender = None

    async def publish(self, event: LaunchEvent) -> None:
        """Publish a single event to the configured Service Bus topic."""
        if not self._connection_string:
            logger.debug("event_skipped_no_servicebus", event_type=event.event_type)
            return

        try:
            from azure.servicebus.aio import ServiceBusClient
            from azure.servicebus import ServiceBusMessage

            async with ServiceBusClient.from_connection_string(self._connection_string) as sb_client:
                async with sb_client.get_topic_sender(topic_name=self._topic) as sender:
                    message = ServiceBusMessage(
                        body=json.dumps(event.model_dump(), default=str),
                        subject=event.event_type,
                        content_type="application/json",
                        application_properties={
                            "correlationId": event.correlation_id,
                            "severity": event.severity,
                            "source": event.source,
                        },
                    )
                    await sender.send_messages(message)
                    logger.debug("event_published", event_type=event.event_type, topic=self._topic)

        except ImportError:
            logger.warning("azure_servicebus_not_installed")
        except Exception as e:
            # Swallow publish failures — launch must continue
            logger.warning("event_publish_failed", event_type=event.event_type, error=str(e))

    async def close(self) -> None:
        """Clean up resources."""
        pass  # Connections are managed per-publish via async context managers
