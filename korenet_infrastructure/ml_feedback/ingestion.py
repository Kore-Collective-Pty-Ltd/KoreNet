"""Service Bus ingestion for the ML feedback loop.

Real peek-lock consumer: every received message is explicitly completed,
dead-lettered (on schema violation), or abandoned (on transient processing
failure) — never silently dropped. Azure SDKs are imported lazily so the rest
of the package imports without ``azure-servicebus`` installed.
"""

from __future__ import annotations

import json
import logging
from typing import Callable

from .config import FeedbackLoopSettings
from .models import AgentTraceEvent

logger = logging.getLogger("korenet.ml_feedback.ingestion")


class FeedbackIngestor:
    """Drains the feedback topic into a list of :class:`AgentTraceEvent`.

    Parameters
    ----------
    settings:
        Resolved loop settings.
    credential_factory:
        Optional zero-arg callable returning an Azure credential. Defaults to
        :class:`azure.identity.DefaultAzureCredential` (Workload Identity
        in-cluster). Injectable for testing.
    """

    def __init__(
        self,
        settings: FeedbackLoopSettings,
        credential_factory: Callable[[], object] | None = None,
    ) -> None:
        self._settings = settings
        self._credential_factory = credential_factory

    def _credential(self) -> object:
        if self._credential_factory is not None:
            return self._credential_factory()
        from azure.identity import DefaultAzureCredential  # lazy

        return DefaultAzureCredential()

    def drain(self) -> list[AgentTraceEvent]:
        """Receive up to ``max_messages`` traces, acking each one.

        Returns the successfully-parsed events. Malformed payloads are
        dead-lettered with reason ``schema-violation`` and excluded.
        """
        from azure.servicebus import ServiceBusClient  # lazy

        s = self._settings
        events: list[AgentTraceEvent] = []
        credential = self._credential()

        with ServiceBusClient(s.servicebus_namespace, credential) as client:  # type: ignore[arg-type]
            receiver = client.get_subscription_receiver(
                topic_name=s.feedback_topic,
                subscription_name=s.feedback_subscription,
                max_wait_time=s.receive_timeout_s,
            )
            with receiver:
                remaining = s.max_messages
                while remaining > 0:
                    batch = receiver.receive_messages(
                        max_message_count=min(50, remaining),
                        max_wait_time=s.receive_timeout_s,
                    )
                    if not batch:
                        break
                    for message in batch:
                        remaining -= 1
                        try:
                            payload = json.loads(str(message))
                            event = AgentTraceEvent.from_dict(payload)
                        except (ValueError, json.JSONDecodeError) as exc:
                            logger.warning(
                                "dead-lettering malformed feedback trace: %s", exc
                            )
                            receiver.dead_letter_message(
                                message,
                                reason="schema-violation",
                                error_description=str(exc),
                            )
                            continue
                        try:
                            events.append(event)
                            receiver.complete_message(message)
                        except Exception as exc:  # noqa: BLE001 - transient broker/processing failure
                            logger.error(
                                "abandoning feedback trace for redelivery: %s", exc
                            )
                            receiver.abandon_message(message)
        logger.info("ingested %d feedback traces", len(events))
        return events
