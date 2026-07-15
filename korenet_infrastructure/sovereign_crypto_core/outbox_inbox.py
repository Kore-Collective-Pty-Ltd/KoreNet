"""Enhancement — transactional Outbox / Inbox for fabric-first messaging.

Consolidates the at-least-once-delivery / exactly-once-effect guarantees every
outbound fabric-channel publish and inbound event handler needs, so no message
is dropped and none is applied twice.

  * **Outbox** — durably stage an outbound message on enqueue (idempotent on
    ``message_id``), then mark it dispatched only after the publish is
    confirmed. A relay re-dispatches ``pending()`` safely; duplicate enqueues
    are suppressed. Transient failures are retried with a **bounded** attempt
    budget; exhaustion routes the message to a dead-letter set (never a silent
    drop).
  * **Inbox** — dedupe inbound messages on ``message_id`` so a redelivered
    event is applied **exactly once**.

Every record carries ``correlationId`` and ``causationId`` for traceable,
replayable flows. In-memory and thread-safe; a persistent store can implement
the same contract without changing callers.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from .errors import SovereignCoreError


class OutboxInboxError(SovereignCoreError):
    code = "OUTBOX_INBOX_ERROR"
    category = "infrastructure"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class OutboxStatus(str, Enum):
    PENDING = "PENDING"  # staged, awaiting confirmed dispatch
    DISPATCHED = "DISPATCHED"  # publish confirmed (terminal success)
    FAILED = "FAILED"  # retry budget exhausted (dead-letter, terminal)


@dataclass
class OutboxRecord:
    message_id: str
    topic: str
    correlation_id: str
    causation_id: str
    payload: Dict[str, Any]
    status: OutboxStatus = OutboxStatus.PENDING
    attempts: int = 0
    last_error: str = ""
    enqueued_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "messageId": self.message_id,
            "topic": self.topic,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "payload": self.payload,
            "status": self.status.value,
            "attempts": self.attempts,
            "lastError": self.last_error,
            "enqueuedAt": self.enqueued_at,
        }


class Outbox:
    """At-least-once delivery with exactly-once effect and bounded retries."""

    def __init__(self, *, max_attempts: int = 5) -> None:
        if not isinstance(max_attempts, int) or max_attempts < 1:
            raise OutboxInboxError("max_attempts must be an int >= 1")
        self._lock = threading.RLock()
        self._records: Dict[str, OutboxRecord] = {}
        self._max_attempts = max_attempts

    def enqueue(
        self,
        message_id: str,
        topic: str,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        *,
        causation_id: str = "",
    ) -> OutboxRecord:
        """Stage an outbound message; idempotent on ``message_id``."""
        if not message_id:
            raise OutboxInboxError("message_id is required (fail-closed)")
        if not topic:
            raise OutboxInboxError("topic is required (fail-closed)")
        if not correlation_id:
            raise OutboxInboxError("correlation_id is required (fail-closed)")
        with self._lock:
            existing = self._records.get(message_id)
            if existing is not None:
                return existing  # duplicate enqueue suppressed
            record = OutboxRecord(
                message_id=message_id,
                topic=topic,
                correlation_id=correlation_id,
                causation_id=causation_id,
                payload=dict(payload or {}),
            )
            self._records[message_id] = record
            return record

    def pending(self) -> List[OutboxRecord]:
        with self._lock:
            return [
                r for r in self._records.values() if r.status is OutboxStatus.PENDING
            ]

    def dead_letters(self) -> List[OutboxRecord]:
        with self._lock:
            return [
                r for r in self._records.values() if r.status is OutboxStatus.FAILED
            ]

    def mark_dispatched(self, message_id: str) -> OutboxRecord:
        """Mark a message dispatched after a confirmed publish (idempotent)."""
        with self._lock:
            record = self._require(message_id)
            if record.status is OutboxStatus.FAILED:
                raise OutboxInboxError(
                    f"message '{message_id}' is dead-lettered; cannot dispatch "
                    f"(fail-closed)"
                )
            record.status = OutboxStatus.DISPATCHED
            return record

    def mark_failed(self, message_id: str, reason: str) -> OutboxRecord:
        """Record a transient dispatch failure; dead-letter on budget exhaustion."""
        with self._lock:
            record = self._require(message_id)
            if record.status is OutboxStatus.DISPATCHED:
                return record  # already delivered; ignore late failure
            record.attempts += 1
            record.last_error = reason
            if record.attempts >= self._max_attempts:
                record.status = OutboxStatus.FAILED
            return record

    def get(self, message_id: str) -> Optional[OutboxRecord]:
        with self._lock:
            return self._records.get(message_id)

    def _require(self, message_id: str) -> OutboxRecord:
        record = self._records.get(message_id)
        if record is None:
            raise OutboxInboxError(f"unknown outbox message_id '{message_id}'")
        return record


@dataclass(frozen=True)
class InboxEntry:
    message_id: str
    correlation_id: str
    processed_at: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "messageId": self.message_id,
            "correlationId": self.correlation_id,
            "processedAt": self.processed_at,
        }


class Inbox:
    """Inbound dedupe: apply each ``message_id`` exactly once."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._seen: Dict[str, InboxEntry] = {}

    def already_processed(self, message_id: str) -> bool:
        with self._lock:
            return message_id in self._seen

    def mark_processed(self, message_id: str, correlation_id: str) -> bool:
        """Mark inbound message handled. Returns True if newly marked, False if
        this is a duplicate delivery that must be skipped (exactly-once effect).
        """
        if not message_id:
            raise OutboxInboxError("message_id is required (fail-closed)")
        if not correlation_id:
            raise OutboxInboxError("correlation_id is required (fail-closed)")
        with self._lock:
            if message_id in self._seen:
                return False
            self._seen[message_id] = InboxEntry(
                message_id=message_id,
                correlation_id=correlation_id,
                processed_at=_utcnow(),
            )
            return True
