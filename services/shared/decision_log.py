"""Decision logging & explainability for KoreNet (Genesis Block 07, E021).

Every automated or agent decision that affects value or governance is recorded as
a structured, KoreID-anchored, tamper-evident ``DecisionRecord`` capturing the
actor, inputs, the policies/rules applied, the outcome, and a human-readable
rationale. Decisions are explainable (reconstruct why) and contestable (a decision
can be challenged and the challenge is itself logged and linked).

Doctrine: NO_SIGNATURE_NO_TRUST (each record commits to its content via KoreID),
NO_SILENT_FAILURES (a decision missing a rationale is rejected). Tier-2 decisions
(money / settlement / arming) MUST be explainable.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "DecisionError",
    "DecisionRecord",
    "Challenge",
    "DecisionLog",
]

_TYPE = "DEC"
_DOMAIN = "DECISION"
_CH_TYPE = "CHAL"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DecisionError(Exception):
    """Raised on any decision-log rule violation. Fail-closed."""


@dataclass(frozen=True)
class DecisionRecord:
    """An immutable, explainable record of a single decision."""

    id: str
    actor: str
    action: str
    tier: int
    inputs: Mapping[str, Any]
    policy_refs: Sequence[str]
    outcome: str
    rationale: str
    correlation_id: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "actor": self.actor,
            "action": self.action,
            "tier": self.tier,
            "inputs": dict(self.inputs),
            "policy_refs": list(self.policy_refs),
            "outcome": self.outcome,
            "rationale": self.rationale,
            "correlation_id": self.correlation_id,
            "at": self.at.isoformat(),
        }

    def verify(self) -> bool:
        """Re-derive the KoreID from content and confirm integrity."""
        expected = koreid.mint(
            _TYPE,
            _DOMAIN,
            _payload(
                self.actor,
                self.action,
                self.tier,
                self.inputs,
                self.policy_refs,
                self.outcome,
                self.rationale,
                self.correlation_id,
            ),
            when=self.at,
        )
        return expected == self.id


@dataclass(frozen=True)
class Challenge:
    """A logged contest of a prior decision (contestability)."""

    id: str
    decision_id: str
    challenger: str
    reason: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "decision_id": self.decision_id,
            "challenger": self.challenger,
            "reason": self.reason,
            "at": self.at.isoformat(),
        }


def _payload(
    actor: str,
    action: str,
    tier: int,
    inputs: Mapping[str, Any],
    policy_refs: Sequence[str],
    outcome: str,
    rationale: str,
    correlation_id: str,
) -> Dict[str, Any]:
    return {
        "actor": actor,
        "action": action,
        "tier": tier,
        "inputs": dict(inputs),
        "policy_refs": sorted(policy_refs),
        "outcome": outcome,
        "rationale": rationale,
        "correlation_id": correlation_id,
    }


class DecisionLog:
    """Append-only, explainable, contestable decision log."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._decisions: Dict[str, DecisionRecord] = {}
        self._challenges: Dict[str, List[Challenge]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def log(
        self,
        actor: str,
        action: str,
        outcome: str,
        rationale: str,
        correlation_id: str,
        *,
        tier: int = 0,
        inputs: Optional[Mapping[str, Any]] = None,
        policy_refs: Sequence[str] = (),
    ) -> DecisionRecord:
        koreid.validate(actor)
        if not action:
            raise DecisionError("action is required")
        if not outcome:
            raise DecisionError("outcome is required")
        if not rationale:
            # Explainability is mandatory (NO_SILENT_FAILURES).
            raise DecisionError("rationale is required for every decision")
        if not correlation_id:
            raise DecisionError("correlation_id is required")
        if not (0 <= tier <= 2):
            raise DecisionError("tier must be within [0, 2]")

        when = self._clock().astimezone(timezone.utc)
        inputs = dict(inputs or {})
        kid = koreid.mint(
            _TYPE,
            _DOMAIN,
            _payload(
                actor,
                action,
                tier,
                inputs,
                policy_refs,
                outcome,
                rationale,
                correlation_id,
            ),
            when=when,
        )
        record = DecisionRecord(
            id=kid,
            actor=actor,
            action=action,
            tier=tier,
            inputs=inputs,
            policy_refs=tuple(policy_refs),
            outcome=outcome,
            rationale=rationale,
            correlation_id=correlation_id,
            at=when,
        )
        self._decisions[kid] = record
        self._challenges[kid] = []
        self._emit("decision.logged", record.as_dict())
        return record

    def get(self, decision_id: str) -> DecisionRecord:
        if decision_id not in self._decisions:
            raise DecisionError(f"unknown decision: {decision_id}")
        return self._decisions[decision_id]

    def explain(self, decision_id: str) -> Dict[str, Any]:
        """Return a human-readable explanation of a decision (E021)."""
        record = self.get(decision_id)
        if not record.verify():
            raise DecisionError("decision failed integrity verification")
        return {
            "decision": record.as_dict(),
            "explanation": (
                f"{record.actor} performed {record.action!r} (tier {record.tier}) "
                f"resulting in {record.outcome!r} because: {record.rationale}"
            ),
            "policies_applied": list(record.policy_refs),
            "challenges": [c.as_dict() for c in self._challenges.get(decision_id, [])],
        }

    def challenge(self, decision_id: str, challenger: str, reason: str) -> Challenge:
        record = self.get(decision_id)
        koreid.validate(challenger)
        if not reason:
            raise DecisionError("challenge reason is required")
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            _CH_TYPE,
            _DOMAIN,
            {"decision_id": decision_id, "challenger": challenger, "reason": reason},
            parent=record.id,
            when=when,
        )
        ch = Challenge(
            id=kid,
            decision_id=decision_id,
            challenger=challenger,
            reason=reason,
            at=when,
        )
        self._challenges[decision_id].append(ch)
        self._emit("decision.challenged", ch.as_dict())
        return ch

    def by_correlation(self, correlation_id: str) -> List[Dict[str, Any]]:
        return [
            d.as_dict()
            for d in self._decisions.values()
            if d.correlation_id == correlation_id
        ]
