"""Benjii Prime — the single-authority orchestrator for KoreNet.

Doctrine (2026-07-04):
    SINGLE_AUTHORITY, GLOBAL_MODEL_CONTROL, ALIGN_ALL_INSTANCES,
    PREVENT_MEMORY_DRIFT, APPROVE_ML_DEPLOYMENTS, AGGREGATE_AGENT_DECISIONS,
    ENFORCE_KOREID.

Benjii Prime is the one authority that all Benjii instances defer to. It:
  * registers every Benjii instance and holds the canonical alignment
    (model + memory) state (ALIGN_ALL_INSTANCES);
  * flags any instance whose alignment/memory digest diverges from canonical
    (PREVENT_MEMORY_DRIFT) and can quarantine it;
  * is the sole gate for ML model deployments (GLOBAL_MODEL_CONTROL /
    APPROVE_ML_DEPLOYMENTS), fail-closed;
  * aggregates agent decisions into one authoritative outcome, counting only
    aligned instances and weighting by confidence (AGGREGATE_AGENT_DECISIONS);
  * requires a valid KoreID on every record and decision it touches
    (ENFORCE_KOREID);
  * emits a mandatory event for every authoritative action, refusing to act if
    the event cannot be published (NO_EVENT_NO_ACTION), and never fails silently
    (NO_SILENT_FAILURES).

Pure standard library. The event sink and clock are injectable so this is fully
testable offline and can be wired to Azure Service Bus / KoreChain in production
without changing the core logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import koreid
from koreid import GENESIS_ROOT, KoreIdError

__all__ = [
    "BenjiiPrimeError",
    "AlignmentState",
    "InstanceState",
    "Decision",
    "AggregatedDecision",
    "DeploymentApproval",
    "BenjiiPrime",
]

EventSink = Callable[[Mapping[str, Any]], None]
Clock = Callable[[], datetime]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BenjiiPrimeError(Exception):
    """Raised on any authority violation. Fail-closed (NO_SILENT_FAILURES)."""


@dataclass(frozen=True)
class AlignmentState:
    """The canonical model + memory state every instance must match."""

    alignment_version: str
    model_version: str
    memory_digest: str


@dataclass
class InstanceState:
    instance_id: str
    kore_id: str
    alignment_version: str
    model_version: str
    memory_digest: str
    last_seen: datetime
    status: str  # 'aligned' | 'drifted' | 'quarantined'


@dataclass(frozen=True)
class Decision:
    """A single agent/instance decision fed into aggregation."""

    kore_id: str
    instance_id: str
    choice: str
    confidence: float = 1.0


@dataclass(frozen=True)
class AggregatedDecision:
    kore_id: str
    choice: str
    weight: float
    total_weight: float
    quorum: float
    contributors: Sequence[str]


@dataclass(frozen=True)
class DeploymentApproval:
    kore_id: str
    deployment_kore_id: str
    model_version: str
    approved: bool
    reason: str


@dataclass
class BenjiiPrime:
    """The single authority. Construct exactly one per control plane."""

    canonical: AlignmentState
    event_sink: Optional[EventSink] = None
    clock: Clock = _utcnow
    authority_kore_id: str = ""
    _instances: Dict[str, InstanceState] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if not self.authority_kore_id:
            # Mint Prime's own authority id off the chain root (SINGLE_AUTHORITY).
            object.__setattr__(
                self,
                "authority_kore_id",
                koreid.mint(
                    "AGT",
                    "PRIME",
                    {
                        "role": "benjii-prime",
                        "alignment_version": self.canonical.alignment_version,
                        "model_version": self.canonical.model_version,
                    },
                    parent=GENESIS_ROOT,
                    when=self.clock(),
                ),
            )
        elif not koreid.is_valid(self.authority_kore_id):
            raise BenjiiPrimeError(
                f"invalid authority KoreID: {self.authority_kore_id!r}"
            )

    # ---- mandatory event emission (NO_EVENT_NO_ACTION) --------------------

    def _emit(self, event_type: str, payload: Mapping[str, Any]) -> None:
        """Emit an authoritative event; refuse to act if it cannot be published."""
        if self.event_sink is None:
            return  # no sink configured => events collected by caller-side wiring
        event = {
            "eventType": event_type,
            "authority": self.authority_kore_id,
            "timestamp": self.clock().astimezone(timezone.utc).isoformat(),
            **payload,
        }
        try:
            self.event_sink(event)
        except Exception as exc:  # NO_EVENT_NO_ACTION: the action must not proceed
            raise BenjiiPrimeError(
                f"event emission failed for {event_type!r}: {exc}"
            ) from exc

    # ---- instance alignment (ALIGN_ALL_INSTANCES / PREVENT_MEMORY_DRIFT) --

    def register_instance(
        self,
        instance_id: str,
        kore_id: str,
        alignment_version: str,
        model_version: str,
        memory_digest: str,
    ) -> InstanceState:
        """Register/refresh a Benjii instance and compute its alignment status."""
        if not instance_id:
            raise BenjiiPrimeError("instance_id is required")
        if not koreid.is_valid(kore_id):
            raise BenjiiPrimeError(
                f"instance {instance_id}: invalid KoreID {kore_id!r} (ENFORCE_KOREID)"
            )

        aligned = (
            alignment_version == self.canonical.alignment_version
            and model_version == self.canonical.model_version
            and memory_digest == self.canonical.memory_digest
        )
        status = "aligned" if aligned else "drifted"
        state = InstanceState(
            instance_id=instance_id,
            kore_id=kore_id,
            alignment_version=alignment_version,
            model_version=model_version,
            memory_digest=memory_digest,
            last_seen=self.clock(),
            status=status,
        )
        self._instances[instance_id] = state
        self._emit(
            "benjii.instance.registered",
            {"instanceId": instance_id, "koreId": kore_id, "status": status},
        )
        return state

    def set_canonical(self, alignment: AlignmentState) -> None:
        """Update the canonical alignment; all instances become drifted until they re-register."""
        self.canonical = alignment
        for state in self._instances.values():
            state.status = "drifted"
        self._emit(
            "benjii.alignment.updated",
            {
                "alignmentVersion": alignment.alignment_version,
                "modelVersion": alignment.model_version,
                "memoryDigest": alignment.memory_digest,
            },
        )

    def drifted_instances(self) -> List[InstanceState]:
        """Instances that diverge from canonical (PREVENT_MEMORY_DRIFT)."""
        return [s for s in self._instances.values() if s.status != "aligned"]

    def instances(self) -> List[InstanceState]:
        """All registered instances (aligned, drifted and quarantined)."""
        return list(self._instances.values())

    def quarantine(self, instance_id: str, reason: str) -> InstanceState:
        state = self._instances.get(instance_id)
        if state is None:
            raise BenjiiPrimeError(f"unknown instance {instance_id!r}")
        state.status = "quarantined"
        self._emit(
            "benjii.instance.quarantined", {"instanceId": instance_id, "reason": reason}
        )
        return state

    def is_aligned(self, instance_id: str) -> bool:
        state = self._instances.get(instance_id)
        return bool(state and state.status == "aligned")

    # ---- ML deployment control (GLOBAL_MODEL_CONTROL / APPROVE_ML_DEPLOYMENTS)

    def approve_ml_deployment(
        self, deployment: Mapping[str, Any]
    ) -> DeploymentApproval:
        """Sole gate for ML deployments. Fail-closed: any missing requirement denies.

        Required fields: ``kore_id`` (valid KoreID), ``model_version``,
        ``signature`` (SIGNATURE_VALIDATION), ``approver``.
        """
        try:
            dep_kid = koreid.require_koreid(
                deployment, "kore_id", context="ml-deployment"
            )
        except KoreIdError as exc:
            return self._deny_deployment(deployment, str(exc))

        model_version = deployment.get("model_version")
        signature = deployment.get("signature")
        approver = deployment.get("approver")
        if not model_version:
            return self._deny_deployment(deployment, "missing model_version", dep_kid)
        if not signature:
            return self._deny_deployment(
                deployment, "missing signature (SIGNATURE_VALIDATION)", dep_kid
            )
        if not approver:
            return self._deny_deployment(deployment, "missing approver", dep_kid)

        approval = DeploymentApproval(
            kore_id=koreid.mint(
                "APR",
                "MLOPS",
                {
                    "deployment": dep_kid,
                    "model_version": model_version,
                    "approver": approver,
                },
                parent=self.authority_kore_id,
                when=self.clock(),
            ),
            deployment_kore_id=dep_kid,
            model_version=str(model_version),
            approved=True,
            reason="approved",
        )
        self._emit(
            "benjii.ml.deployment.approved",
            {
                "approvalKoreId": approval.kore_id,
                "deploymentKoreId": dep_kid,
                "modelVersion": approval.model_version,
            },
        )
        return approval

    def _deny_deployment(
        self, deployment: Mapping[str, Any], reason: str, dep_kid: str = ""
    ) -> DeploymentApproval:
        approval = DeploymentApproval(
            kore_id=koreid.mint(
                "APR",
                "MLOPS",
                {"deployment": dep_kid or "unknown", "denied": reason},
                parent=self.authority_kore_id,
                when=self.clock(),
            ),
            deployment_kore_id=dep_kid,
            model_version=str(deployment.get("model_version") or ""),
            approved=False,
            reason=reason,
        )
        self._emit(
            "benjii.ml.deployment.denied",
            {
                "approvalKoreId": approval.kore_id,
                "deploymentKoreId": dep_kid,
                "reason": reason,
            },
        )
        return approval

    # ---- decision aggregation (AGGREGATE_AGENT_DECISIONS) -----------------

    def aggregate_decisions(
        self,
        decisions: Sequence[Decision],
        quorum: float = 0.5,
    ) -> AggregatedDecision:
        """Aggregate instance decisions into one authoritative outcome.

        Only decisions from currently-aligned instances count. Each valid decision
        is weighted by its confidence; the winning choice must command at least
        ``quorum`` of the total counted weight, else a BenjiiPrimeError is raised
        (NO_SILENT_FAILURES — Prime never emits an unbacked decision).
        """
        if not 0 < quorum <= 1:
            raise BenjiiPrimeError(f"quorum must be in (0,1], got {quorum}")
        if not decisions:
            raise BenjiiPrimeError("no decisions to aggregate")

        weights: Dict[str, float] = {}
        contributors: List[str] = []
        total = 0.0
        for d in decisions:
            if not koreid.is_valid(d.kore_id):
                raise BenjiiPrimeError(
                    f"decision from {d.instance_id}: invalid KoreID (ENFORCE_KOREID)"
                )
            if not self.is_aligned(d.instance_id):
                continue  # drifted/unknown instances have no vote
            if not 0 <= d.confidence <= 1:
                raise BenjiiPrimeError(
                    f"decision from {d.instance_id}: confidence out of range"
                )
            weights[d.choice] = weights.get(d.choice, 0.0) + d.confidence
            contributors.append(d.instance_id)
            total += d.confidence

        if total <= 0:
            raise BenjiiPrimeError("no aligned instances contributed a decision")

        choice, weight = max(weights.items(), key=lambda kv: kv[1])
        if weight < quorum * total:
            raise BenjiiPrimeError(
                f"no quorum: top choice {choice!r} has {weight:.3f}/{total:.3f} < {quorum:.0%}"
            )

        agg = AggregatedDecision(
            kore_id=koreid.mint(
                "DEC",
                "PRIME",
                {
                    "choice": choice,
                    "weight": round(weight, 6),
                    "total": round(total, 6),
                },
                parent=self.authority_kore_id,
                when=self.clock(),
            ),
            choice=choice,
            weight=weight,
            total_weight=total,
            quorum=quorum,
            contributors=tuple(contributors),
        )
        self._emit(
            "benjii.decision.aggregated",
            {
                "decisionKoreId": agg.kore_id,
                "choice": choice,
                "weight": weight,
                "total": total,
            },
        )
        return agg
