"""Domain models for the Event Compliance Monitor.

Deterministic, explainable, auditable. No LLM, no floats used for control logic.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Verdict(str, enum.Enum):
    """Outcome of reconciling a workflow instance against its expectation rule."""

    PASS = "PASS"  # every mandated event observed (and ordering/timeliness ok)
    GAP = "GAP"  # a mandated event is missing after the deadline
    STALE = "STALE"  # a mandated successor arrived too late / not within window
    PENDING = "PENDING"  # not yet complete, still inside the allowed window


@dataclass(frozen=True)
class ObservedEvent:
    """A single event observed on a stream for one workflow instance."""

    event_type: str
    correlation_id: str
    occurred_at: datetime

    def __post_init__(self) -> None:
        if not self.event_type:
            raise ValueError("event_type is required")
        if not self.correlation_id:
            raise ValueError("correlation_id is required")
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware (UTC)")


@dataclass(frozen=True)
class ExpectationRule:
    """The mandated event pattern for a workflow type.

    - ``required``: event types that MUST all be present for a PASS.
    - ``ordering``: optional (predecessor, successor) pairs that must occur in order.
    - ``max_latency_seconds``: max seconds a successor may lag its predecessor before
      the check is flagged STALE (0 disables timeliness checks).
    - ``deadline_seconds``: seconds from the first observed event after which a still
      incomplete instance is a GAP rather than PENDING.
    """

    workflow_type: str
    required: Tuple[str, ...]
    ordering: Tuple[Tuple[str, str], ...] = ()
    max_latency_seconds: int = 0
    deadline_seconds: int = 3600

    def __post_init__(self) -> None:
        if not self.workflow_type:
            raise ValueError("workflow_type is required")
        if not self.required:
            raise ValueError("at least one required event type is needed")
        req = set(self.required)
        for pre, post in self.ordering:
            if pre not in req or post not in req:
                raise ValueError(
                    f"ordering pair ({pre},{post}) references an event not in required"
                )
        if self.deadline_seconds <= 0:
            raise ValueError("deadline_seconds must be positive")


@dataclass(frozen=True)
class ControlCheck:
    """Immutable, auditable record of one reconciliation."""

    check_id: str
    workflow_type: str
    correlation_id: str
    expected: Tuple[str, ...]
    observed: Tuple[str, ...]
    missing: Tuple[str, ...]
    verdict: Verdict
    detail: str
    at: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, object]:
        return {
            "checkId": self.check_id,
            "workflowType": self.workflow_type,
            "correlationId": self.correlation_id,
            "expected": list(self.expected),
            "observed": list(self.observed),
            "missing": list(self.missing),
            "verdict": self.verdict.value,
            "detail": self.detail,
            "at": self.at.isoformat(),
        }
