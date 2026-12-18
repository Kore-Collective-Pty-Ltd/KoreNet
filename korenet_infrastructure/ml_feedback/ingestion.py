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

from .config import FeedbackLoopSettings, FeedbackSource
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

    @staticmethod
    def _parse_message(payload: object, source: FeedbackSource) -> AgentTraceEvent:
        """Parse one decoded payload per the source's mode.

        ``strict`` requires agent-trace fields (missing -> dead-letter).
        ``system`` maps heterogeneous telemetry tolerantly (never dead-letters
        for shape; only non-object payloads raise).
        """
        if source.mode == "strict":
            return AgentTraceEvent.from_dict(payload)  # type: ignore[arg-type]
        return AgentTraceEvent.from_system_event(payload, source.topic)  # type: ignore[arg-type]

    def ingest_all(self) -> list[AgentTraceEvent]:
        """Drain every configured source for full-system ML ingestion.

        Each source is consumed on its own dedicated subscription so live
        operational consumers of shared topics are unaffected. Per-source
        failures (e.g. a missing subscription) are logged and skipped — one
        unreachable source never blocks ingestion of the rest.
        """
        all_events: list[AgentTraceEvent] = []
        for source in self._settings.feedback_sources:
            try:
                events = self._drain_source(source)
            except Exception as exc:  # noqa: BLE001 - isolate per-source failure
                logger.error(
                    "skipping source topic=%s subscription=%s: %s",
                    source.topic,
                    source.subscription,
                    exc,
                )
                continue
            all_events.extend(events)
        logger.info(
            "ingested %d traces across %d sources",
            len(all_events),
            len(self._settings.feedback_sources),
        )
        return all_events

    def _drain_source(self, source: FeedbackSource) -> list[AgentTraceEvent]:
        """Drain a single Service Bus source, acking every message."""
        from azure.servicebus import ServiceBusClient  # lazy

        s = self._settings
        events: list[AgentTraceEvent] = []
        credential = self._credential()

        with ServiceBusClient(s.servicebus_namespace, credential) as client:  # type: ignore[arg-type]
            receiver = client.get_subscription_receiver(
                topic_name=source.topic,
                subscription_name=source.subscription,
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
                            event = self._parse_message(payload, source)
                        except (ValueError, json.JSONDecodeError) as exc:
                            logger.warning(
                                "dead-lettering malformed payload (topic=%s): %s",
                                source.topic,
                                exc,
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
                                "abandoning trace for redelivery (topic=%s): %s",
                                source.topic,
                                exc,
                            )
                            receiver.abandon_message(message)
        logger.info("ingested %d traces from topic=%s", len(events), source.topic)
        return events

    def drain(self) -> list[AgentTraceEvent]:
        """Receive up to ``max_messages`` traces from the primary feedback topic.

        Retained for backward compatibility; :meth:`ingest_all` is the
        full-system entry point. Acks each message exactly once.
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
