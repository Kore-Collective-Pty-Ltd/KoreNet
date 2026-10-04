"""Enhancement — controlled, journaled replay / resync.

A thin capability layered on the existing hash-chained :class:`EventLog` and the
canonical :class:`OperationEnvelope`. It is NOT a shadow ledger: it reuses the
event-sourcing backbone for integrity and the envelope for the operation
contract, adding the two things replay safety needs and the backbone lacks:

  * **idempotent recording** keyed on ``(idempotencyKey, status)`` so a retried
    or replayed operation is suppressed rather than duplicated; and
  * a **fail-closed double-spend guard** — once an ``idempotencyKey`` reaches a
    terminal status (FINAL / REJECTED / FAILED / COMPENSATED) the journal
    refuses to re-open a money-moving state for that key.

Every recorded operation carries ``correlationId`` and ``causationId`` so an
interrupted flow can be replayed along its provable causal chain.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .envelope import OperationEnvelope, OperationStatus
from .errors import SovereignCoreError
from .event_sourcing import EventLog

# Statuses after which an operation is settled/closed; a new money-moving
# attempt on the same idempotency key would be a double-spend.
_TERMINAL = frozenset(
    {
        OperationStatus.FINAL,
        OperationStatus.REJECTED,
        OperationStatus.FAILED,
        OperationStatus.COMPENSATED,
    }
)
# Statuses that (re-)commit funds; refused after a terminal state is reached.
_MONEY_MOVING_OPEN = frozenset(
    {
        OperationStatus.PENDING,
        OperationStatus.AUTHORIZED,
        OperationStatus.SUBMITTED,
    }
)


class ReplayError(SovereignCoreError):
    code = "REPLAY_JOURNAL_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class ReplayMarker:
    """A durable marker of where an operation stands in its replay lifecycle."""

    idempotency_key: str
    correlation_id: str
    causation_id: str
    operation: str
    status: OperationStatus
    seq: int
    duplicate: bool = False

    @property
    def terminal(self) -> bool:
        return self.status in _TERMINAL

    def to_dict(self) -> Dict[str, object]:
        return {
            "idempotencyKey": self.idempotency_key,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "operation": self.operation,
            "status": self.status.value,
            "seq": self.seq,
            "duplicate": self.duplicate,
            "terminal": self.terminal,
        }


class ReplayJournal:
    """Idempotent, fail-closed, hash-chained replay/resync journal."""

    def __init__(self, log: Optional[EventLog] = None) -> None:
        self._lock = threading.RLock()
        self._log = log if log is not None else EventLog()
        self._seen: Dict[Tuple[str, OperationStatus], int] = {}
        self._last: Dict[str, ReplayMarker] = {}

    @property
    def log(self) -> EventLog:
        return self._log

    def record(self, envelope: OperationEnvelope) -> ReplayMarker:
        """Record an operation state transition; idempotent and fail-closed.

        Re-recording the exact same ``(idempotencyKey, status)`` is suppressed
        (returns the prior marker with ``duplicate=True`` and appends no event).
        Re-opening a money-moving state after a terminal status is refused.
        """
        if not isinstance(envelope, OperationEnvelope):
            raise ReplayError("record requires an OperationEnvelope")
        idem = envelope.idempotency_key
        status = envelope.status
        with self._lock:
            seen_key = (idem, status)
            if seen_key in self._seen:
                prior = self._last[idem]
                return ReplayMarker(
                    idempotency_key=idem,
                    correlation_id=prior.correlation_id,
                    causation_id=prior.causation_id,
                    operation=prior.operation,
                    status=status,
                    seq=self._seen[seen_key],
                    duplicate=True,
                )
            last = self._last.get(idem)
            if (
                last is not None
                and last.status in _TERMINAL
                and status in _MONEY_MOVING_OPEN
            ):
                raise ReplayError(
                    f"idempotency_key '{idem}' already reached terminal status "
                    f"{last.status.value}; refusing to re-open a money-moving "
                    f"operation (no double-spend on replay)"
                )
            event = self._log.append(
                event_type=f"op.{envelope.operation}.{status.value}",
                uetr=envelope.uetr,
                correlation_id=envelope.correlation_id,
                payload={
                    "idempotencyKey": idem,
                    "causationId": envelope.causation_id,
                    "operation": envelope.operation,
                    "status": status.value,
                },
            )
            marker = ReplayMarker(
                idempotency_key=idem,
                correlation_id=envelope.correlation_id,
                causation_id=envelope.causation_id,
                operation=envelope.operation,
                status=status,
                seq=event.seq,
            )
            self._seen[seen_key] = event.seq
            self._last[idem] = marker
            return marker

    def resync(self, idempotency_key: str) -> Optional[ReplayMarker]:
        """Return the latest known marker for a key (controlled replay input)."""
        with self._lock:
            return self._last.get(idempotency_key)

    def is_replayable(self, idempotency_key: str) -> bool:
        """True if the key is unknown or not yet terminal (safe to (re)drive)."""
        with self._lock:
            marker = self._last.get(idempotency_key)
            return marker is None or marker.status not in _TERMINAL

    def markers(self) -> List[ReplayMarker]:
        with self._lock:
            return list(self._last.values())

    def verify(self) -> bool:
        """Delegate to the hash-chained backbone; False on any tamper/break."""
        return self._log.verify_chain()
