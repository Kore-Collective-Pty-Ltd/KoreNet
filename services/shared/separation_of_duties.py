"""Separation-of-Duties (SoD) Enforcement for KoreNet (Enhancement #28, Rank 8).

A cross-workflow duty ledger that prevents any single actor (human or agent) from
holding a toxic combination of duties within one workflow instance — e.g. propose +
approve + execute of the same gated action. It is called by the Approval Matrix (#25)
at approval time and by the runbook executor at execution time (defeating
time-of-check/time-of-use gaps).

Doctrine:
  - FAIL-CLOSED: an unresolved conflict blocks the duty (never a silent allow).
  - RE-CHECK AT EXECUTION: the executor re-verifies (executor != proposer/approver)
    so a change between check and use cannot slip a toxic combination through.
  - BREAK-GLASS IS LOUDER, NOT SILENT: overriding a conflict requires a *higher*
    quorum of distinct approvers (none of them the acting subject), is anchored, and
    emits an override record — it is never a quiet bypass.
  - APPEND-ONLY + ANCHORED: every duty record / conflict / override is committed to a
    KoreID hash-chain; the chain is tamper-evident and verifiable.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "SoDError",
    "SoDViolation",
    "SoDRule",
    "SeparationOfDuties",
    "DEFAULT_PROPOSE_APPROVE_EXECUTE",
]

_TYPE = "SOD"
_DOMAIN = "SEPDUTY"

# Break-glass override requires at least this many distinct approvers (fail-closed).
_MIN_BREAK_GLASS_APPROVERS = 2


class SoDError(ValueError):
    """Raised on invalid SoD input."""


class SoDViolation(SoDError):
    """Raised (fail-closed) when a duty would create a toxic combination."""


def _now(when: Optional[datetime]) -> datetime:
    return (when or datetime.now(timezone.utc)).astimezone(timezone.utc)


@dataclass(frozen=True)
class SoDRule:
    """A set of mutually-incompatible duties. A single actor may hold at most ONE
    duty from this set within a given workflow instance."""

    rule_id: str
    incompatible_duties: FrozenSet[str]
    scope: str = "*"  # workflow-type scope; "*" applies to all

    def __post_init__(self) -> None:
        if not self.rule_id:
            raise SoDError("rule_id is required")
        if len(self.incompatible_duties) < 2:
            raise SoDError("incompatible_duties must contain at least two duties")

    def conflict(self, held: FrozenSet[str], new_duty: str) -> bool:
        """True iff assigning ``new_duty`` conflicts with any duty already ``held``
        under this rule (both fall in the incompatible set and differ)."""
        if new_duty not in self.incompatible_duties:
            return False
        return any(d in self.incompatible_duties and d != new_duty for d in held)

    def as_dict(self) -> Dict[str, object]:
        return {
            "ruleId": self.rule_id,
            "incompatibleDuties": sorted(self.incompatible_duties),
            "scope": self.scope,
        }


# Classic three-way SoD: propose / approve / execute are mutually exclusive per actor.
DEFAULT_PROPOSE_APPROVE_EXECUTE = SoDRule(
    rule_id="propose-approve-execute",
    incompatible_duties=frozenset({"propose", "approve", "execute"}),
)


@dataclass
class _Workflow:
    workflow_id: str
    scope: str
    # actor_sub -> set of duties held
    duties: Dict[str, set] = field(default_factory=dict)
    overrides: List[Dict[str, object]] = field(default_factory=list)


class SeparationOfDuties:
    """In-memory, append-only, KoreID-anchored SoD duty ledger."""

    def __init__(self, rules: Optional[Sequence[SoDRule]] = None) -> None:
        self._rules: List[SoDRule] = (
            list(rules) if rules else [DEFAULT_PROPOSE_APPROVE_EXECUTE]
        )
        self._workflows: Dict[str, _Workflow] = {}
        self._chain_head: str = koreid.GENESIS_ROOT
        self._log: List[Dict[str, object]] = []

    # -- internal ----------------------------------------------------------

    def _anchor(self, event: str, payload: Mapping[str, object], when: datetime) -> str:
        record = {"event": event, "at": when.isoformat(), "payload": dict(payload)}
        anchor_id = koreid.mint(
            _TYPE, _DOMAIN, record, parent=self._chain_head, when=when
        )
        self._chain_head = anchor_id
        self._log.append({"anchorId": anchor_id, **record})
        return anchor_id

    def _wf(self, workflow_id: str, scope: str = "*") -> _Workflow:
        wf = self._workflows.get(workflow_id)
        if wf is None:
            wf = _Workflow(workflow_id=workflow_id, scope=scope)
            self._workflows[workflow_id] = wf
        return wf

    def _applicable_rules(self, scope: str) -> List[SoDRule]:
        return [r for r in self._rules if r.scope in ("*", scope)]

    def add_rule(self, rule: SoDRule) -> None:
        if any(r.rule_id == rule.rule_id for r in self._rules):
            raise SoDError(f"rule already exists: {rule.rule_id!r}")
        self._rules.append(rule)

    # -- checks + records --------------------------------------------------

    def check(
        self, workflow_id: str, actor_sub: str, duty: str, *, scope: str = "*"
    ) -> Tuple[bool, str]:
        """Non-mutating conflict check. Returns (ok, reason). ``ok`` False means the
        duty would create a toxic combination for this actor in this workflow."""
        wf = self._workflows.get(workflow_id)
        held = frozenset(wf.duties.get(actor_sub, set())) if wf else frozenset()
        for rule in self._applicable_rules(scope):
            if rule.conflict(held, duty):
                clash = sorted(held & rule.incompatible_duties)
                return (
                    False,
                    f"SoD conflict under {rule.rule_id!r}: actor already holds "
                    f"{clash} (incompatible with {duty!r})",
                )
        return True, "ok"

    def record_duty(
        self,
        workflow_id: str,
        actor_sub: str,
        duty: str,
        *,
        scope: str = "*",
        when: Optional[datetime] = None,
    ) -> str:
        """Record that ``actor_sub`` performed ``duty`` in ``workflow_id``. Raises
        SoDViolation (fail-closed) if it would create a toxic combination."""
        if not workflow_id or not actor_sub or not duty:
            raise SoDError("workflow_id, actor_sub and duty are required")
        ok, reason = self.check(workflow_id, actor_sub, duty, scope=scope)
        ts = _now(when)
        if not ok:
            self._anchor(
                "conflict_blocked",
                {
                    "workflowId": workflow_id,
                    "actor": actor_sub,
                    "duty": duty,
                    "reason": reason,
                },
                ts,
            )
            raise SoDViolation(reason)
        wf = self._wf(workflow_id, scope)
        wf.duties.setdefault(actor_sub, set()).add(duty)
        return self._anchor(
            "duty_recorded",
            {"workflowId": workflow_id, "actor": actor_sub, "duty": duty},
            ts,
        )

    def verify_execution(
        self, workflow_id: str, executor_sub: str, *, scope: str = "*"
    ) -> bool:
        """Execution-time re-check (TOCTOU defense): True iff the executor may execute
        — i.e. recording the ``execute`` duty for them would NOT conflict. Does NOT
        mutate; the caller records the duty on actual execution."""
        ok, _ = self.check(workflow_id, executor_sub, "execute", scope=scope)
        return ok

    # -- break-glass (louder, never silent) --------------------------------

    def break_glass(
        self,
        workflow_id: str,
        actor_sub: str,
        duty: str,
        justification: str,
        approver_subs: Sequence[str],
        *,
        scope: str = "*",
        when: Optional[datetime] = None,
    ) -> str:
        """Override an SoD conflict. FAIL-CLOSED: requires >= 2 DISTINCT approvers,
        none of whom is the acting subject, plus a justification. Records the override
        and the duty, and anchors both. Raises if the quorum/justification is insufficient.
        """
        if not justification or not justification.strip():
            raise SoDError("break-glass requires a justification")
        distinct = {a for a in approver_subs if a and a != actor_sub}
        if len(distinct) < _MIN_BREAK_GLASS_APPROVERS:
            raise SoDError(
                f"break-glass requires >= {_MIN_BREAK_GLASS_APPROVERS} distinct "
                f"approvers (excluding the acting subject)"
            )
        ts = _now(when)
        wf = self._wf(workflow_id, scope)
        override = {
            "workflowId": workflow_id,
            "actor": actor_sub,
            "duty": duty,
            "justification": justification,
            "approvers": sorted(distinct),
        }
        wf.overrides.append(override)
        wf.duties.setdefault(actor_sub, set()).add(duty)
        return self._anchor("break_glass_override", override, ts)

    # -- introspection -----------------------------------------------------

    def duties_of(self, workflow_id: str, actor_sub: str) -> List[str]:
        wf = self._workflows.get(workflow_id)
        return sorted(wf.duties.get(actor_sub, set())) if wf else []

    def actors_for_duty(self, workflow_id: str, duty: str) -> List[str]:
        wf = self._workflows.get(workflow_id)
        if wf is None:
            return []
        return sorted(a for a, ds in wf.duties.items() if duty in ds)

    def overrides(self, workflow_id: str) -> List[Dict[str, object]]:
        wf = self._workflows.get(workflow_id)
        return list(wf.overrides) if wf else []

    # -- audit chain -------------------------------------------------------

    @property
    def chain_head(self) -> str:
        return self._chain_head

    def audit_log(self) -> Sequence[Dict[str, object]]:
        return tuple(self._log)

    def verify_chain(self) -> bool:
        """Recompute the KoreID hash-chain end-to-end; True iff untampered."""
        parent = koreid.GENESIS_ROOT
        for entry in self._log:
            anchor_id = entry["anchorId"]
            record = {
                "event": entry["event"],
                "at": entry["at"],
                "payload": entry["payload"],
            }
            when = datetime.fromisoformat(str(entry["at"]))
            expected = koreid.mint(_TYPE, _DOMAIN, record, parent=parent, when=when)
            if expected != anchor_id:
                return False
            parent = str(anchor_id)
        return parent == self._chain_head
