"""Saga / compensation orchestration for KoreNet (Genesis Block 07, E090).

Consistent multi-step value flows. A saga is an ordered list of steps, each with a
forward action and a compensating (undo) action. Steps execute in order; if any
step fails, the already-completed steps are compensated in reverse order so the
system is left consistent (no partial value moves). Every transition is
KoreID-anchored and emitted (NO_SILENT_FAILURES).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

# Canonical payment-truth controls (services/shared, optional import): a saga
# commits or compensates internal side-effects — each outcome is recorded as
# an InternalOutcomeDecision and saga results carry
# canonicalEvidenceClass=None. A committed saga is NEVER
# beneficiary_credit / end_to_end evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "saga-orchestrator",
        log_path=os.environ.get("SAGA_ORCHESTRATOR_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:shared-saga-orchestrator",
    )
    if _tw is not None
    else None
)

_SAGA_TRUTH_NOTE = (
    "internal saga orchestration outcome — not rail-settlement, "
    "destination-posting, or beneficiary-credit evidence"
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the saga."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the saga
        pass


__all__ = [
    "SagaError",
    "SagaStep",
    "SagaResult",
    "Saga",
]

_DOMAIN = "EXEC"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SagaError(Exception):
    """Raised when a saga fails and (optionally) after compensation. Fail-closed."""

    def __init__(self, message: str, *, compensated: bool = False) -> None:
        super().__init__(message)
        self.compensated = compensated


@dataclass
class SagaStep:
    """A single saga step: a forward action and its compensating action.

    ``action`` and ``compensate`` are zero-arg callables. ``action`` performs the
    forward effect; ``compensate`` reverses it. ``compensate`` may be omitted for
    steps that need no undo (e.g. an idempotent read).
    """

    name: str
    action: Callable[[], Any]
    compensate: Optional[Callable[[], Any]] = None


@dataclass(frozen=True)
class SagaResult:
    """The outcome of running a saga."""

    id: str
    status: str  # COMMITTED | COMPENSATED
    completed_steps: Sequence[str]
    compensated_steps: Sequence[str]
    error: Optional[str]
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "completed_steps": list(self.completed_steps),
            "compensated_steps": list(self.compensated_steps),
            "error": self.error,
            "at": self.at.isoformat(),
            "canonicalEvidenceClass": None,
            "truthNote": _SAGA_TRUTH_NOTE,
        }


class Saga:
    """An ordered saga with automatic reverse-order compensation on failure."""

    def __init__(
        self,
        name: str,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not name:
            raise SagaError("saga name is required")
        self._name = name
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._steps: List[SagaStep] = []

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def add_step(
        self,
        name: str,
        action: Callable[[], Any],
        compensate: Optional[Callable[[], Any]] = None,
    ) -> "Saga":
        if not name:
            raise SagaError("step name is required")
        if any(s.name == name for s in self._steps):
            raise SagaError(f"duplicate step name: {name}")
        if not callable(action):
            raise SagaError("action must be callable")
        if compensate is not None and not callable(compensate):
            raise SagaError("compensate must be callable")
        self._steps.append(SagaStep(name, action, compensate))
        return self

    def run(self, correlation_id: str) -> SagaResult:
        """Execute steps in order; on failure, compensate completed steps reversed.

        Returns a COMMITTED result if all steps succeed. If a step raises, the
        completed steps are compensated in reverse order and a COMPENSATED
        ``SagaResult`` is returned wrapped in ``SagaError`` (fail-closed) so the
        caller cannot mistake a rolled-back saga for success.
        """
        if not correlation_id:
            raise SagaError("correlation_id is required")
        if not self._steps:
            raise SagaError("saga has no steps")

        when = self._clock().astimezone(timezone.utc)
        saga_id = koreid.mint(
            "SAGA",
            _DOMAIN,
            {
                "name": self._name,
                "steps": [s.name for s in self._steps],
                "correlation_id": correlation_id,
            },
            when=when,
        )
        completed: List[SagaStep] = []
        for step in self._steps:
            try:
                step.action()
                completed.append(step)
                self._emit("saga.step.completed", {"saga": saga_id, "step": step.name})
            except Exception as exc:  # forward failure -> compensate
                compensated = self._compensate(saga_id, completed)
                result = SagaResult(
                    id=saga_id,
                    status="COMPENSATED",
                    completed_steps=[s.name for s in completed],
                    compensated_steps=compensated,
                    error=f"step {step.name!r} failed: {exc}",
                    at=self._clock().astimezone(timezone.utc),
                )
                self._emit("saga.compensated", result.as_dict())
                _record_decision(
                    scope=f"saga:{saga_id}",
                    decision="fail_closed",
                    rule_id="saga_orchestrator.run",
                    next_action="saga compensated; reconcile before any retry",
                )
                raise SagaError(result.error, compensated=True) from exc

        result = SagaResult(
            id=saga_id,
            status="COMMITTED",
            completed_steps=[s.name for s in completed],
            compensated_steps=[],
            error=None,
            at=self._clock().astimezone(timezone.utc),
        )
        self._emit("saga.committed", result.as_dict())
        _record_decision(
            scope=f"saga:{saga_id}",
            decision="accept_for_purpose",
            rule_id="saga_orchestrator.run",
            evidence_ref=saga_id,
            next_action="consume committed saga side-effects; internal outcome only",
        )
        return result

    def _compensate(self, saga_id: str, completed: Sequence[SagaStep]) -> List[str]:
        compensated: List[str] = []
        for step in reversed(completed):
            if step.compensate is None:
                continue
            try:
                step.compensate()
                compensated.append(step.name)
                self._emit(
                    "saga.step.compensated", {"saga": saga_id, "step": step.name}
                )
            except Exception as exc:  # compensation failure must not be silent
                self._emit(
                    "korenet-infrastructure-errors",
                    {
                        "correlationId": saga_id,
                        "severity": "CRITICAL",
                        "error": f"compensation for {step.name!r} failed: {exc}",
                    },
                )
                raise SagaError(
                    f"CRITICAL: compensation for {step.name!r} failed: {exc}",
                    compensated=False,
                ) from exc
        return compensated
