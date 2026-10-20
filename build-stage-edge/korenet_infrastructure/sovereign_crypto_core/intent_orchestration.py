"""Enhancement #3 — Intent-based orchestration.

A caller expresses *what* they want (an Intent) rather than *how*; a registered
per-kind solver compiles the intent into a concrete, ordered plan of steps, and
the planner emits a deterministic plan hash / receipt. Solvers are injected so
the orchestration logic stays independent of any specific rail.

Fail-closed:
* an intent past its deadline → raises;
* an intent kind with no registered solver → raises;
* a solver that returns no steps, or raises → raises (never emits an empty
  plan).
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Tuple

from .errors import SovereignCoreError


class IntentError(SovereignCoreError):
    code = "INTENT_ORCHESTRATION_ERROR"
    category = "infrastructure"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class IntentStatus(str, Enum):
    PLANNED = "PLANNED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class Intent:
    intent_id: str
    kind: str
    source: str
    destination: str
    asset: str
    amount_minor: int
    deadline_epoch: int
    constraints: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.intent_id or not self.kind:
            raise IntentError("intent_id and kind are required")
        if not self.source or not self.destination or not self.asset:
            raise IntentError("source, destination and asset are required")
        if self.amount_minor <= 0:
            raise IntentError("amount_minor must be positive")
        if self.deadline_epoch < 0:
            raise IntentError("deadline_epoch must be non-negative")


@dataclass(frozen=True)
class PlanStep:
    step_no: int
    action: str
    params: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.step_no < 1:
            raise IntentError("step_no must be >= 1")
        if not self.action:
            raise IntentError("action is required")


@dataclass(frozen=True)
class IntentPlan:
    intent_id: str
    steps: Tuple[PlanStep, ...]
    plan_hash: str
    created_at: str

    def to_dict(self) -> dict:
        return {
            "intentId": self.intent_id,
            "steps": [
                {"stepNo": s.step_no, "action": s.action, "params": s.params}
                for s in self.steps
            ],
            "planHash": self.plan_hash,
            "createdAt": self.created_at,
        }


# IntentSolver: (intent) -> ordered list of PlanStep.
IntentSolver = Callable[[Intent], List[PlanStep]]


class IntentPlanner:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._solvers: Dict[str, IntentSolver] = {}

    def register_solver(self, kind: str, solver: IntentSolver) -> None:
        with self._lock:
            if not kind:
                raise IntentError("solver kind is required")
            if kind in self._solvers:
                raise IntentError(f"solver already registered for kind '{kind}'")
            self._solvers[kind] = solver

    def plan(self, intent: Intent, *, now_epoch: int) -> IntentPlan:
        if now_epoch > intent.deadline_epoch:
            raise IntentError(
                f"intent '{intent.intent_id}' past deadline "
                f"({now_epoch} > {intent.deadline_epoch})"
            )
        with self._lock:
            solver = self._solvers.get(intent.kind)
        if solver is None:
            raise IntentError(f"no solver registered for intent kind '{intent.kind}'")

        try:
            steps = list(solver(intent))
        except Exception as exc:  # fail-closed
            raise IntentError(f"solver for '{intent.kind}' failed: {exc}") from exc

        if not steps:
            raise IntentError("solver produced an empty plan (fail-closed)")

        # Normalize step ordering and validate contiguity.
        steps = sorted(steps, key=lambda s: s.step_no)
        for expected, step in enumerate(steps, start=1):
            if step.step_no != expected:
                raise IntentError(
                    f"plan steps must be contiguous from 1; got {step.step_no} "
                    f"at position {expected}"
                )

        return self._finalize(intent, tuple(steps))

    def _finalize(self, intent: Intent, steps: Tuple[PlanStep, ...]) -> IntentPlan:
        body = json.dumps(
            {
                "intentId": intent.intent_id,
                "kind": intent.kind,
                "asset": intent.asset,
                "amountMinor": intent.amount_minor,
                "steps": [
                    {"stepNo": s.step_no, "action": s.action, "params": s.params}
                    for s in steps
                ],
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        plan_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
        return IntentPlan(
            intent_id=intent.intent_id,
            steps=steps,
            plan_hash=plan_hash,
            created_at=_utcnow(),
        )
