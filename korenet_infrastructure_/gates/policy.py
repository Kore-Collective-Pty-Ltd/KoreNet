"""Policy definitions for the KoreNet Gate Control System.

Policy is data, not code: a deployment can retune thresholds and approver
rosters without a redeploy. What a deployment cannot do is widen the engine's
semantics — an empty allow-list always fails closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Mapping

from .models import GateMode, GateType

DEFAULT_MIN_JUSTIFICATION = 40


def _as_frozenset(value: Any) -> frozenset[str]:
    if value is None:
        return frozenset()
    if isinstance(value, str):
        return frozenset({value.strip()} - {""})
    if isinstance(value, Iterable):
        return frozenset(item for item in (str(x).strip() for x in value) if item)
    return frozenset()


def _opt_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class GatePolicy:
    """Configuration for a single gate.

    ``authorised_approvers`` / ``override_principals`` being empty means *no
    one* is authorised, not *everyone* — an empty allow-list fails closed.
    """

    gate: GateType
    mode: GateMode = GateMode.APPROVAL_REQUIRED
    required_approvals: int = 1
    authorised_approvers: frozenset[str] = frozenset()
    segregation_of_duties: bool = True
    override_allowed: bool = False
    override_principals: frozenset[str] = frozenset()
    min_justification_chars: int = DEFAULT_MIN_JUSTIFICATION
    require_confirmation_phrase: bool = False
    require_pnr_armed: bool = False
    max_risk_score: float | None = None
    max_amount: float | None = None
    description: str = ""

    def with_mode(self, mode: GateMode) -> "GatePolicy":
        return replace(self, mode=mode)

    def approver_authorised(self, approver_id: str) -> bool:
        return bool(approver_id) and approver_id in self.authorised_approvers

    def override_principal_authorised(self, principal_id: str) -> bool:
        return bool(principal_id) and principal_id in self.override_principals

    @classmethod
    def from_dict(cls, gate: GateType, raw: Mapping[str, Any]) -> "GatePolicy":
        mode = GateMode.parse(raw.get("mode")) or GateMode.APPROVAL_REQUIRED
        required = raw.get("required_approvals", raw.get("requiredApprovals", 1))
        try:
            required_approvals = max(0, int(required))
        except (TypeError, ValueError):
            required_approvals = 1
        min_just = raw.get("min_justification_chars", raw.get("minJustificationChars"))
        try:
            min_justification = max(0, int(min_just))
        except (TypeError, ValueError):
            min_justification = DEFAULT_MIN_JUSTIFICATION
        return cls(
            gate=gate,
            mode=mode,
            required_approvals=required_approvals,
            authorised_approvers=_as_frozenset(
                raw.get("authorised_approvers", raw.get("authorisedApprovers"))
            ),
            segregation_of_duties=bool(
                raw.get("segregation_of_duties", raw.get("segregationOfDuties", True))
            ),
            override_allowed=bool(
                raw.get("override_allowed", raw.get("overrideAllowed", False))
            ),
            override_principals=_as_frozenset(
                raw.get("override_principals", raw.get("overridePrincipals"))
            ),
            min_justification_chars=min_justification,
            require_confirmation_phrase=bool(
                raw.get(
                    "require_confirmation_phrase",
                    raw.get("requireConfirmationPhrase", False),
                )
            ),
            require_pnr_armed=bool(
                raw.get("require_pnr_armed", raw.get("requirePnrArmed", False))
            ),
            max_risk_score=_opt_float(
                raw.get("max_risk_score", raw.get("maxRiskScore"))
            ),
            max_amount=_opt_float(raw.get("max_amount", raw.get("maxAmount"))),
            description=str(raw.get("description") or ""),
        )


@dataclass(frozen=True, slots=True)
class GatePolicySet:
    """An immutable collection of per-gate policies."""

    policies: Mapping[GateType, GatePolicy] = field(default_factory=dict)

    def get(self, gate: GateType) -> GatePolicy | None:
        return self.policies.get(gate)

    def modes(self) -> dict[str, str]:
        return {g.value: p.mode.value for g, p in self.policies.items()}

    def with_policy(self, policy: GatePolicy) -> "GatePolicySet":
        merged = dict(self.policies)
        merged[policy.gate] = policy
        return GatePolicySet(policies=merged)

    def with_mode(self, gate: GateType, mode: GateMode) -> "GatePolicySet":
        existing = self.policies.get(gate)
        if existing is None:
            return self
        return self.with_policy(existing.with_mode(mode))

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "GatePolicySet":
        policies: dict[GateType, GatePolicy] = {}
        for key, value in raw.items():
            gate = GateType.parse(key)
            if gate is None or not isinstance(value, Mapping):
                continue
            policies[gate] = GatePolicy.from_dict(gate, value)
        return cls(policies=policies)


def default_policy_set(
    approvers: Iterable[str] = (),
    override_principals: Iterable[str] = (),
) -> GatePolicySet:
    """Build the restrictive default policy for all seven gates.

    ``approvers`` and ``override_principals`` are intentionally parameters with
    empty defaults: a caller that supplies neither gets a policy set where
    nothing can be approved and nothing can be overridden. That is the correct
    posture for an unconfigured system.
    """
    roster = _as_frozenset(approvers)
    overriders = _as_frozenset(override_principals)

    specs: tuple[GatePolicy, ...] = (
        GatePolicy(
            gate=GateType.HUMAN_APPROVAL,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=1,
            authorised_approvers=roster,
            override_allowed=True,
            override_principals=overriders,
            description="Generic human-in-the-loop approval.",
        ),
        GatePolicy(
            gate=GateType.RISK,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=1,
            authorised_approvers=roster,
            override_allowed=True,
            override_principals=overriders,
            max_risk_score=0.75,
            description="Blocks actions whose computed risk score exceeds the threshold.",
        ),
        GatePolicy(
            gate=GateType.TREASURY,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=2,
            authorised_approvers=roster,
            override_allowed=False,
            description="Dual control over treasury movements.",
        ),
        GatePolicy(
            gate=GateType.TRADING,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=1,
            authorised_approvers=roster,
            override_allowed=False,
            description="Trading execution authority.",
        ),
        GatePolicy(
            gate=GateType.COMPLIANCE,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=1,
            authorised_approvers=roster,
            override_allowed=False,
            description="Compliance clearance. Never overridable.",
        ),
        GatePolicy(
            gate=GateType.SECURITY,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=1,
            authorised_approvers=roster,
            override_allowed=True,
            override_principals=overriders,
            description="Security clearance for privileged operations.",
        ),
        GatePolicy(
            gate=GateType.PRODUCTION,
            mode=GateMode.APPROVAL_REQUIRED,
            required_approvals=2,
            authorised_approvers=roster,
            override_allowed=False,
            require_confirmation_phrase=True,
            require_pnr_armed=True,
            description=(
                "Production state change. Requires dual approval, the exact "
                "confirmation phrase, and an armed PNR preflight."
            ),
        ),
    )
    return GatePolicySet(policies={p.gate: p for p in specs})
