"""Event-driven settlement consumer — the first runtime consumer of
``sovereign_crypto_core``.

Consumes settlement / operation events off a message bus (Azure Service Bus in
production; any iterable of dict messages in tests) and applies the library's
exactly-once + replay-safety primitives:

  * :class:`Inbox`        — dedupe on ``messageId`` (exactly-once *effect*).
  * :class:`ReplayJournal`— idempotent, hash-chained recording with a
    fail-closed double-spend guard (no re-opening a terminal operation).
  * :class:`Outbox`       — durably stage a diagnostic / audit observation for
    every processed event (at-least-once delivery, bounded retry, dead-letter).

DOCTRINE — READ-ONLY / SHADOW:
    This consumer OBSERVES and journals settlement state transitions for
    replay-safety and audit. It NEVER executes, approves, or reverses a
    payment or settlement. It is fail-closed: malformed messages and
    double-spend attempts are routed to the dead-letter path (an explicit
    outcome the caller must dead-letter on the bus) — never silently dropped.

Every emitted observation carries ``correlationId`` and ``causationId`` for a
traceable, replayable audit chain.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Iterable, Mapping, Optional

from .envelope import EnvelopeValidationError, OperationEnvelope, OperationStatus
from .errors import SovereignCoreError
from .outbox_inbox import Inbox, Outbox
from .replay_journal import ReplayError, ReplayJournal

logger = logging.getLogger("korenet.sovereign_crypto_core.settlement_consumer")

#: Topic onto which the consumer stages its (read-only) diagnostic observations.
DIAGNOSTIC_TOPIC = "korenet-settlement-diagnostics"


class SettlementConsumerError(SovereignCoreError):
    code = "SETTLEMENT_CONSUMER_ERROR"
    category = "settlement"


class ConsumerOutcome(str, Enum):
    """Terminal outcome of handling one inbound message."""

    PROCESSED = "PROCESSED"  # new state transition journaled + observed
    REPLAY_SUPPRESSED = "REPLAY_SUPPRESSED"  # same (idempotencyKey,status) seen
    DUPLICATE = "DUPLICATE"  # same messageId already processed (inbox)
    INVALID = "INVALID"  # malformed message -> dead-letter
    REJECTED_DOUBLE_SPEND = "REJECTED_DOUBLE_SPEND"  # fail-closed -> dead-letter


@dataclass(frozen=True)
class ConsumerResult:
    outcome: ConsumerOutcome
    message_id: str
    correlation_id: str
    detail: str = ""
    marker: Optional[Dict[str, Any]] = field(default=None)

    @property
    def dead_letter(self) -> bool:
        """True when the bus receiver must dead-letter (never complete) this
        message. Only genuinely-unprocessable messages dead-letter; duplicates
        and replay-suppressions are a normal completed outcome."""
        return self.outcome in (
            ConsumerOutcome.INVALID,
            ConsumerOutcome.REJECTED_DOUBLE_SPEND,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome.value,
            "messageId": self.message_id,
            "correlationId": self.correlation_id,
            "detail": self.detail,
            "deadLetter": self.dead_letter,
            "marker": self.marker,
        }


def _get(message: Mapping[str, Any], *keys: str) -> str:
    """Read the first present key (camelCase or snake_case), trimmed."""
    for k in keys:
        if k in message and message[k] is not None:
            return str(message[k]).strip()
    return ""


class SettlementEventConsumer:
    """Bus-agnostic, fail-closed, read-only settlement-event consumer.

    Inject an :class:`Inbox`, :class:`ReplayJournal` and :class:`Outbox` for a
    persistent store; the in-memory defaults are thread-safe and suitable for a
    single-replica worker. ``handle`` is pure w.r.t. the message bus so the full
    consumer logic is unit-testable without any Azure dependency.
    """

    def __init__(
        self,
        *,
        inbox: Optional[Inbox] = None,
        journal: Optional[ReplayJournal] = None,
        outbox: Optional[Outbox] = None,
        diagnostic_topic: str = DIAGNOSTIC_TOPIC,
    ) -> None:
        if not diagnostic_topic:
            raise SettlementConsumerError("diagnostic_topic is required (fail-closed)")
        self._inbox = inbox if inbox is not None else Inbox()
        self._journal = journal if journal is not None else ReplayJournal()
        self._outbox = outbox if outbox is not None else Outbox()
        self._topic = diagnostic_topic

    @property
    def inbox(self) -> Inbox:
        return self._inbox

    @property
    def journal(self) -> ReplayJournal:
        return self._journal

    @property
    def outbox(self) -> Outbox:
        return self._outbox

    def handle(self, message: Mapping[str, Any]) -> ConsumerResult:
        """Process one inbound settlement/operation event exactly once.

        Fail-closed: any message we cannot safely journal is returned with
        ``dead_letter == True`` so the caller dead-letters it on the bus.
        """
        if not isinstance(message, Mapping):
            return ConsumerResult(
                ConsumerOutcome.INVALID, "", "", detail="message must be a mapping"
            )
        message_id = _get(message, "messageId", "message_id")
        correlation_id = _get(message, "correlationId", "correlation_id")

        # A message with no id/correlation cannot be deduped or traced.
        if not message_id or not correlation_id:
            return ConsumerResult(
                ConsumerOutcome.INVALID,
                message_id,
                correlation_id,
                detail="messageId and correlationId are required (fail-closed)",
            )

        # 1. Inbox dedupe — exactly-once effect on redelivery.
        if self._inbox.already_processed(message_id):
            return ConsumerResult(
                ConsumerOutcome.DUPLICATE,
                message_id,
                correlation_id,
                detail="messageId already processed",
            )

        # 2. Parse into the canonical envelope (fail-closed on malformed input).
        try:
            envelope = self._to_envelope(message, correlation_id)
        except (EnvelopeValidationError, ValueError, KeyError) as exc:
            self._stage_observation(
                message_id, correlation_id, ConsumerOutcome.INVALID, None, str(exc)
            )
            return ConsumerResult(
                ConsumerOutcome.INVALID, message_id, correlation_id, detail=str(exc)
            )

        # 3. Record the state transition — idempotent + fail-closed double-spend.
        try:
            marker = self._journal.record(envelope)
        except ReplayError as exc:
            self._stage_observation(
                message_id,
                correlation_id,
                ConsumerOutcome.REJECTED_DOUBLE_SPEND,
                envelope,
                str(exc),
            )
            return ConsumerResult(
                ConsumerOutcome.REJECTED_DOUBLE_SPEND,
                message_id,
                correlation_id,
                detail=str(exc),
            )

        outcome = (
            ConsumerOutcome.REPLAY_SUPPRESSED
            if marker.duplicate
            else ConsumerOutcome.PROCESSED
        )

        # 4. Stage the read-only diagnostic observation (no payment execution).
        self._stage_observation(message_id, correlation_id, outcome, envelope, "")

        # 5. Mark inbound handled — exactly-once effect.
        self._inbox.mark_processed(message_id, correlation_id)

        return ConsumerResult(
            outcome,
            message_id,
            correlation_id,
            detail=f"journaled {envelope.operation}.{envelope.status.value}",
            marker=marker.to_dict(),
        )

    # -- internals ---------------------------------------------------------
    def _to_envelope(
        self, message: Mapping[str, Any], correlation_id: str
    ) -> OperationEnvelope:
        operation = _get(message, "operation")
        if not operation:
            raise EnvelopeValidationError("operation is required")
        idempotency_key = _get(message, "idempotencyKey", "idempotency_key")
        if not idempotency_key:
            raise EnvelopeValidationError("idempotencyKey is required (fail-closed)")
        status_raw = _get(message, "status") or OperationStatus.PENDING.value
        try:
            status = OperationStatus(status_raw.upper())
        except ValueError as exc:
            raise EnvelopeValidationError(
                f"unknown operation status '{status_raw}'"
            ) from exc
        uetr = _get(message, "uetr") or OperationEnvelope.new_uetr()
        causation_id = _get(message, "causationId", "causation_id")
        raw_payload = message.get("payload")
        payload = dict(raw_payload) if isinstance(raw_payload, Mapping) else {}
        return OperationEnvelope(
            operation=operation,
            uetr=uetr,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            status=status,
            payload=payload,
            causation_id=causation_id,
        )

    def _stage_observation(
        self,
        message_id: str,
        correlation_id: str,
        outcome: ConsumerOutcome,
        envelope: Optional[OperationEnvelope],
        detail: str,
    ) -> None:
        """Idempotently stage a read-only audit observation on the outbox."""
        payload: Dict[str, Any] = {
            "observation": "settlement.event.observed",
            "outcome": outcome.value,
            "sourceMessageId": message_id,
            "detail": detail,
        }
        if envelope is not None:
            payload["operation"] = envelope.operation
            payload["status"] = envelope.status.value
            payload["uetr"] = envelope.uetr
            payload["idempotencyKey"] = envelope.idempotency_key
        try:
            self._outbox.enqueue(
                message_id=f"obs-{message_id}",
                topic=self._topic,
                correlation_id=correlation_id,
                payload=payload,
                causation_id=message_id,
            )
        except Exception:  # observation staging must never break consumption
            logger.exception(
                "failed to stage settlement observation for %s", message_id
            )


# ---------------------------------------------------------------------------
# Azure Service Bus adapter (thin, guarded). Not exercised by unit tests — the
# consumer logic above is fully tested bus-free. Mirrors the peek-lock
# discipline: every received message is completed or dead-lettered, never
# silently dropped.
# ---------------------------------------------------------------------------
def run_azure_consumer(
    *,
    topic: str,
    subscription: str,
    connection_string: Optional[str] = None,
    consumer: Optional[SettlementEventConsumer] = None,
    max_wait_time: int = 5,
    max_message_count: int = 20,
    run_once: bool = False,
) -> None:  # pragma: no cover - requires a live Service Bus namespace
    """Peek-lock consume ``subscription`` on ``topic`` and drive the consumer.

    ``connection_string`` defaults to ``$SERVICE_BUS_CONNECTION_STRING``.
    Fail-closed on missing configuration. Set ``run_once`` to drain one batch
    (used by a CronJob); otherwise loops until interrupted.
    """
    import os

    from azure.servicebus import ServiceBusClient  # guarded: prod-only dep

    conn = connection_string or os.environ.get("SERVICE_BUS_CONNECTION_STRING", "")
    if not conn:
        raise SettlementConsumerError(
            "SERVICE_BUS_CONNECTION_STRING is required (fail-closed)"
        )
    consumer = consumer or SettlementEventConsumer()

    with ServiceBusClient.from_connection_string(conn) as client:
        receiver = client.get_subscription_receiver(
            topic_name=topic, subscription_name=subscription
        )
        with receiver:
            while True:
                batch = receiver.receive_messages(
                    max_message_count=max_message_count, max_wait_time=max_wait_time
                )
                if not batch and run_once:
                    return
                for msg in batch:
                    try:
                        body = json.loads(str(msg))
                        result = consumer.handle(body)
                    except json.JSONDecodeError as exc:
                        receiver.dead_letter_message(
                            msg, reason="invalid-json", error_description=str(exc)
                        )
                        continue
                    if result.dead_letter:
                        receiver.dead_letter_message(
                            msg,
                            reason=result.outcome.value,
                            error_description=result.detail,
                        )
                    else:
                        receiver.complete_message(msg)
                if run_once:
                    return


def _main() -> int:  # pragma: no cover - worker entrypoint
    """Worker entrypoint: ``python -m ...settlement_event_consumer``.

    Reads SETTLEMENT_EVENTS_TOPIC / SETTLEMENT_EVENTS_SUBSCRIPTION from the
    environment and consumes until interrupted. Fail-closed on missing config.
    """
    import os

    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    topic = os.environ.get("SETTLEMENT_EVENTS_TOPIC", "").strip()
    subscription = os.environ.get("SETTLEMENT_EVENTS_SUBSCRIPTION", "").strip()
    if not topic or not subscription:
        raise SettlementConsumerError(
            "SETTLEMENT_EVENTS_TOPIC and SETTLEMENT_EVENTS_SUBSCRIPTION are "
            "required (fail-closed)"
        )
    run_azure_consumer(topic=topic, subscription=subscription)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
