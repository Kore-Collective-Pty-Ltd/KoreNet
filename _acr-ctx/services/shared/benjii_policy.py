"""Benjii Prime runtime — Policy Engine.

Default-deny, environment-gated, risk-tiered authorisation for every intended
action. The engine is the single source of truth for whether an action may run,
what approvals it needs, and whether it is a hard stop.

Governing rules (fail-closed):
  * Unknown actions are DENIED in every mode — including break-glass. Break-glass
    only relaxes the *approval* requirement for KNOWN action paths; it never
    permits an unregistered action.
  * Production CRITICAL actions require executive + security approval.
  * ``safe_mode`` forces a hard stop on HIGH/CRITICAL actions regardless of env.
  * Every result carries an explicit ``reason`` (allow or deny).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence

from benjii_runtime_domain import Environment, PolicyDecision, RiskLevel

__all__ = ["ActionPolicy", "PolicyEngine", "DEFAULT_ACTION_POLICIES"]


@dataclass(frozen=True)
class ActionPolicy:
    """Static policy for a single known action."""

    action_name: str
    risk: RiskLevel
    # Environments in which the action is permitted at all.
    allowed_environments: Sequence[Environment]
    # Required approver roles by environment. Missing env => no approval needed.
    required_approvals: Mapping[str, Sequence[str]]
    # Break-glass may skip approvals for this KNOWN action when true.
    break_glass_eligible: bool = True
    # Hard-stop actions can never auto-execute; they always require approval.
    hard_stop: bool = False


def _p(
    name: str,
    risk: RiskLevel,
    envs: Sequence[Environment],
    approvals: Optional[Mapping[str, Sequence[str]]] = None,
    *,
    break_glass_eligible: bool = True,
    hard_stop: bool = False,
) -> ActionPolicy:
    return ActionPolicy(
        action_name=name,
        risk=risk,
        allowed_environments=tuple(envs),
        required_approvals=dict(approvals or {}),
        break_glass_eligible=break_glass_eligible,
        hard_stop=hard_stop,
    )


_ALL = (Environment.DEV, Environment.STAGING, Environment.PRODUCTION)
_NONPROD = (Environment.DEV, Environment.STAGING)

# Canonical action registry. Anything not present here is UNKNOWN -> deny.
DEFAULT_ACTION_POLICIES: Dict[str, ActionPolicy] = {
    # Simulations — safe, sandboxed, no live connectors.
    "run_extreme_simulation": _p("run_extreme_simulation", RiskLevel.LOW, _ALL),
    "run_real_world_simulation": _p("run_real_world_simulation", RiskLevel.LOW, _ALL),
    "run_financial_close_simulation": _p(
        "run_financial_close_simulation", RiskLevel.MEDIUM, _ALL
    ),
    "run_full_simulation_suite": _p(
        "run_full_simulation_suite", RiskLevel.MEDIUM, _ALL
    ),
    # Payment control.
    "hold_payment": _p(
        "hold_payment",
        RiskLevel.MEDIUM,
        _ALL,
        {"production": ("operations",)},
    ),
    "release_payment": _p(
        "release_payment",
        RiskLevel.CRITICAL,
        _ALL,
        {
            "staging": ("operations",),
            "production": ("executive", "security"),
        },
        hard_stop=True,
    ),
    # Vault governance (never real destructive key deletion here).
    "lock_vault": _p(
        "lock_vault",
        RiskLevel.HIGH,
        _ALL,
        {"staging": ("security",), "production": ("executive", "security")},
    ),
    # Infrastructure.
    "reroute_traffic": _p(
        "reroute_traffic",
        RiskLevel.HIGH,
        _ALL,
        {"production": ("operations", "security")},
    ),
    "isolate_workload": _p(
        "isolate_workload",
        RiskLevel.HIGH,
        _ALL,
        {"production": ("operations", "security")},
    ),
    # Break-glass control itself is always approval-heavy in prod.
    "activate_break_glass": _p(
        "activate_break_glass",
        RiskLevel.CRITICAL,
        _ALL,
        {"staging": ("security",), "production": ("executive", "security")},
        break_glass_eligible=False,
    ),
    "deactivate_break_glass": _p("deactivate_break_glass", RiskLevel.LOW, _ALL),
    # Release preparation (read-only planning; never a live prod rollout).
    "validate_deployment_readiness": _p(
        "validate_deployment_readiness", RiskLevel.LOW, _ALL
    ),
    "prepare_prod_release": _p(
        "prepare_prod_release",
        RiskLevel.MEDIUM,
        _ALL,
        {"production": ("executive",)},
    ),
    "validate_canary": _p("validate_canary", RiskLevel.MEDIUM, _ALL),
    "execute_rollback_plan": _p(
        "execute_rollback_plan",
        RiskLevel.HIGH,
        _ALL,
        {"production": ("operations", "security")},
    ),
    # Approval intake actions (handled by the loop, always low-risk).
    "request_approval": _p("request_approval", RiskLevel.LOW, _ALL),
    "record_approval_decision": _p("record_approval_decision", RiskLevel.LOW, _ALL),
    # Registry / sync integrity checks.
    "check_registry_integrity": _p("check_registry_integrity", RiskLevel.LOW, _ALL),
    "check_sync_state": _p("check_sync_state", RiskLevel.LOW, _ALL),
    "compliance_validate": _p("compliance_validate", RiskLevel.MEDIUM, _ALL),
    "settlement_verify": _p("settlement_verify", RiskLevel.MEDIUM, _ALL),
    "reconciliation_trigger": _p("reconciliation_trigger", RiskLevel.MEDIUM, _ALL),
    "financial_close": _p(
        "financial_close",
        RiskLevel.HIGH,
        _ALL,
        {"production": ("executive",)},
    ),
    "health_review": _p("health_review", RiskLevel.LOW, _ALL),
}


class PolicyEngine:
    """Evaluates intended actions against the action registry."""

    def __init__(
        self,
        *,
        environment: Optional[Environment] = None,
        safe_mode: Optional[bool] = None,
        policies: Optional[Mapping[str, ActionPolicy]] = None,
    ) -> None:
        self.environment = environment or Environment(
            (os.getenv("RUNTIME_ENV") or "dev").strip().lower()
            if (os.getenv("RUNTIME_ENV") or "dev").strip().lower()
            in {"dev", "staging", "production"}
            else "dev"
        )
        self.safe_mode = (
            safe_mode
            if safe_mode is not None
            else (os.getenv("SAFE_MODE", "true").strip().lower() == "true")
        )
        self._policies: Dict[str, ActionPolicy] = dict(
            policies or DEFAULT_ACTION_POLICIES
        )

    def known_actions(self) -> List[str]:
        return sorted(self._policies.keys())

    def evaluate(
        self,
        action_name: str,
        *,
        break_glass_active: bool = False,
    ) -> PolicyDecision:
        env_value = self.environment.value
        policy = self._policies.get(action_name)

        # (1) Unknown action -> DENY, always, even under break-glass.
        if policy is None:
            return PolicyDecision(
                allowed=False,
                reason=f"unknown action '{action_name}' is denied by default-deny policy",
                risk=RiskLevel.CRITICAL,
                requires_approval=False,
                required_approvals=(),
                hard_stop=True,
                action_name=action_name,
                environment=env_value,
                safe_mode=self.safe_mode,
            )

        # (2) Environment gating.
        if self.environment not in policy.allowed_environments:
            return PolicyDecision(
                allowed=False,
                reason=f"action '{action_name}' is not permitted in environment '{env_value}'",
                risk=policy.risk,
                requires_approval=False,
                required_approvals=(),
                hard_stop=True,
                action_name=action_name,
                environment=env_value,
                safe_mode=self.safe_mode,
            )

        required = list(policy.required_approvals.get(env_value, ()))

        # (3) Safe mode hard-stops HIGH/CRITICAL actions.
        if self.safe_mode and policy.risk in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            return PolicyDecision(
                allowed=False,
                reason=(
                    f"safe_mode is active: {policy.risk.value} action '{action_name}' "
                    "is hard-stopped"
                ),
                risk=policy.risk,
                requires_approval=True,
                required_approvals=required or ["security"],
                hard_stop=True,
                action_name=action_name,
                environment=env_value,
                safe_mode=self.safe_mode,
            )

        # (4) Break-glass: relax approvals ONLY for eligible KNOWN actions.
        if break_glass_active and policy.break_glass_eligible and not policy.hard_stop:
            return PolicyDecision(
                allowed=True,
                reason=(
                    f"break-glass active: known action '{action_name}' permitted "
                    "without standing approvals (fully audited, BREAK_GLASS flagged)"
                ),
                risk=policy.risk,
                requires_approval=False,
                required_approvals=(),
                hard_stop=False,
                action_name=action_name,
                environment=env_value,
                safe_mode=self.safe_mode,
            )

        # (5) Normal path: approvals required if the env demands them or hard-stop.
        requires_approval = bool(required) or policy.hard_stop
        if policy.hard_stop and not required:
            required = (
                ["executive", "security"]
                if self.environment == Environment.PRODUCTION
                else ["security"]
            )

        allowed = not requires_approval
        reason = (
            f"action '{action_name}' allowed in '{env_value}' (risk={policy.risk.value})"
            if allowed
            else (
                f"action '{action_name}' requires approvals {required} in '{env_value}' "
                f"(risk={policy.risk.value})"
            )
        )
        return PolicyDecision(
            allowed=allowed,
            reason=reason,
            risk=policy.risk,
            requires_approval=requires_approval,
            required_approvals=tuple(required),
            hard_stop=policy.hard_stop,
            action_name=action_name,
            environment=env_value,
            safe_mode=self.safe_mode,
        )
