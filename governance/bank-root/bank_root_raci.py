"""KoreNet Bank Root Orchestrator — RACI governance enforcement.

Loads config/governance/korenet-bank-root-raci.json and enforces:
  - RACI structural integrity (single Accountable per workstream, valid roles)
  - Separation-of-duties rules for production route activation
  - The root activation gate (fail-closed: every required check must pass)
  - Prohibited automatic actions
  - Error routing / security / production policy invariants

This module never activates anything itself. It only returns decisions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

CONFIG_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "governance"
    / "korenet-bank-root-raci.json"
)

CONFIGURATION_TYPE = "KORENET_BANK_ROOT_RACI"
GATE_RESULT_ENABLED = "ROUTING_ENABLED"
GATE_RESULT_DENIED = "ROUTING_DENIED"

RACI_ASSIGNMENT_KEYS = ("R", "A", "C", "I")

# Actions an actor may attempt against the orchestrator.
ACTION_ACTIVATE_PRODUCTION_ROUTE = "ACTIVATE_PRODUCTION_ROUTE"
ACTION_CREATE_SETTLEMENT_EVIDENCE = "CREATE_SETTLEMENT_EVIDENCE"
ACTION_APPROVE_RECONCILIATION = "APPROVE_RECONCILIATION"
ACTION_AUTHORIZE_ROUTE_OVERRIDE = "AUTHORIZE_ROUTE_OVERRIDE"
ACTION_ENABLE_ROUTE = "ENABLE_ROUTE"
ACTION_ENABLE_BANK_TRUST = "ENABLE_BANK_TRUST"
ACTION_MARK_SETTLED = "MARK_SETTLED"


class RacConfigError(Exception):
    """Raised when the RACI configuration is missing or invalid."""


@dataclass(frozen=True)
class GateEvaluation:
    """Outcome of the root activation gate. Fail-closed."""

    enabled: bool
    result: str
    satisfied: dict[str, str] = field(default_factory=dict)
    failures: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class AuthorizationDecision:
    """Outcome of a separation-of-duties / policy check."""

    allowed: bool
    rule: str
    reason: str


def load_raci(path: Path | str | None = None) -> dict[str, Any]:
    """Load the RACI config. Raises RacConfigError on missing/invalid JSON."""
    cfg_path = Path(path) if path else CONFIG_PATH
    try:
        raw = cfg_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RacConfigError(f"RACI config not readable at {cfg_path}: {exc}") from exc
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RacConfigError(f"RACI config is not valid JSON: {exc}") from exc
    if not isinstance(cfg, dict):
        raise RacConfigError("RACI config must be a JSON object")
    return cfg


def validate_raci(cfg: dict[str, Any]) -> list[str]:
    """Return a list of validation errors. Empty list means valid."""
    errors: list[str] = []

    if cfg.get("configurationType") != CONFIGURATION_TYPE:
        errors.append(
            f"configurationType must be {CONFIGURATION_TYPE!r}, "
            f"got {cfg.get('configurationType')!r}"
        )

    roles = cfg.get("roles")
    if not isinstance(roles, dict) or not roles:
        errors.append("roles must be a non-empty object")
        roles = {}

    workstreams = cfg.get("workstreams")
    if not isinstance(workstreams, list) or not workstreams:
        errors.append("workstreams must be a non-empty array")
        workstreams = []

    seen_ids: set[str] = set()
    for ws in workstreams:
        if not isinstance(ws, dict):
            errors.append("workstream entry must be an object")
            continue
        ws_id = ws.get("id")
        if not ws_id:
            errors.append("workstream missing id")
        elif ws_id in seen_ids:
            errors.append(f"duplicate workstream id {ws_id!r}")
        else:
            seen_ids.add(ws_id)

        for key in ("R", "A"):
            assigned = ws.get(key)
            if not isinstance(assigned, list) or not assigned:
                errors.append(f"{ws_id or '<unknown>'}: {key} must be a non-empty array")
                continue
            for role in assigned:
                if role not in roles:
                    errors.append(f"{ws_id}: unknown role {role!r} in {key}")
        # RACI convention: exactly one Accountable per workstream.
        accountable = ws.get("A") or []
        if isinstance(accountable, list) and len(accountable) != 1:
            errors.append(
                f"{ws_id or '<unknown>'}: must have exactly one Accountable, "
                f"found {len(accountable)}"
            )
        for key in ("C", "I"):
            for role in ws.get(key) or []:
                if role not in roles:
                    errors.append(f"{ws_id}: unknown role {role!r} in {key}")

    sod = cfg.get("separationOfDuties") or {}
    if sod.get("enabled") is not True:
        errors.append("separationOfDuties.enabled must be true")
    rules = sod.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("separationOfDuties.rules must be a non-empty array")
    else:
        for rule in rules:
            if not isinstance(rule, dict) or not rule.get("rule") or not rule.get("description"):
                errors.append("each separation-of-duties rule needs 'rule' and 'description'")

    gate = cfg.get("rootActivationGate") or {}
    required = gate.get("required")
    if not isinstance(required, dict) or not required:
        errors.append("rootActivationGate.required must be a non-empty object")
    if gate.get("result") != GATE_RESULT_ENABLED:
        errors.append(f"rootActivationGate.result must be {GATE_RESULT_ENABLED!r}")

    prohibited = cfg.get("prohibitedAutomaticActions")
    if not isinstance(prohibited, list) or not prohibited or not all(
        isinstance(p, str) and p for p in prohibited
    ):
        errors.append("prohibitedAutomaticActions must be a non-empty array of strings")

    ep = cfg.get("errorPolicy") or {}
    if ep.get("silentErrorsAllowed") is not False:
        errors.append("errorPolicy.silentErrorsAllowed must be false")
    if ep.get("correlationIdRequired") is not True:
        errors.append("errorPolicy.correlationIdRequired must be true")
    if ep.get("transactionalOutboxRequired") is not True:
        errors.append("errorPolicy.transactionalOutboxRequired must be true")
    topics = (ep.get("eventBus") or {}).get("topics") or {}
    if not topics:
        errors.append("errorPolicy.eventBus.topics must be non-empty")
    channels = (ep.get("teams") or {}).get("channels") or {}
    if not channels:
        errors.append("errorPolicy.teams.channels must be non-empty")
    if (ep.get("teams") or {}).get("sensitiveDataAllowed") is not False:
        errors.append("errorPolicy.teams.sensitiveDataAllowed must be false")

    sp = cfg.get("securityPolicy") or {}
    if sp.get("credentialStore") != "KoreVault":
        errors.append("securityPolicy.credentialStore must be 'KoreVault'")
    for flag in (
        "tokenizedAccountReferencesRequired",
        "immutableAuditTrailRequired",
        "fourEyesApprovalRequired",
        "leastPrivilegeRequired",
    ):
        if sp.get(flag) is not True:
            errors.append(f"securityPolicy.{flag} must be true")
    for flag in (
        "fullAccountNumbersInConfig",
        "privateKeysInConfig",
        "apiSecretsInConfig",
    ):
        if sp.get(flag) is not False:
            errors.append(f"securityPolicy.{flag} must be false")

    pp = cfg.get("productionPolicy") or {}
    if pp.get("initialProductionRoutingEnabled") is not False:
        errors.append("productionPolicy.initialProductionRoutingEnabled must be false")
    if pp.get("automaticBankDiscoveryAllowed") is not True:
        errors.append("productionPolicy.automaticBankDiscoveryAllowed must be true")
    if pp.get("automaticCandidateRootCreationAllowed") is not True:
        errors.append("productionPolicy.automaticCandidateRootCreationAllowed must be true")
    for flag in (
        "automaticBankTrustAllowed",
        "automaticRouteActivationAllowed",
        "automaticSettlementAllowed",
    ):
        if pp.get(flag) is not False:
            errors.append(f"productionPolicy.{flag} must be false")
    if pp.get("productionActivationAuthority") != "RELEASE_AUTHORITY":
        errors.append("productionPolicy.productionActivationAuthority must be 'RELEASE_AUTHORITY'")

    return errors


class BankRootRac:
    """Enforcement facade over a validated RACI configuration."""

    def __init__(self, cfg: dict[str, Any]):
        errors = validate_raci(cfg)
        if errors:
            raise RacConfigError("; ".join(errors))
        self._cfg = cfg
        self._workstreams = {ws["id"]: ws for ws in cfg["workstreams"]}
        self._prohibited = frozenset(cfg["prohibitedAutomaticActions"])
        self._required = dict(cfg["rootActivationGate"]["required"])
        self._gate_result = cfg["rootActivationGate"]["result"]
        self._sod_enabled = cfg["separationOfDuties"]["enabled"]

    @classmethod
    def from_file(cls, path: Path | str | None = None) -> "BankRootRac":
        return cls(load_raci(path))

    @property
    def workstreams(self) -> dict[str, dict[str, Any]]:
        return dict(self._workstreams)

    @property
    def roles(self) -> dict[str, Any]:
        return dict(self._cfg["roles"])

    def roles_for(self, workstream_id: str, assignment: str) -> list[str]:
        """Roles assigned to a workstream for R/A/C/I. Fail-closed on bad input."""
        ws = self._workstreams.get(workstream_id)
        if ws is None or assignment not in RACI_ASSIGNMENT_KEYS:
            return []
        return list(ws.get(assignment) or [])

    def is_prohibited_action(self, action: str) -> bool:
        return action in self._prohibited

    def evaluate_activation_gate(
        self, statuses: dict[str, str]
    ) -> GateEvaluation:
        """Evaluate the root activation gate. Fail-closed.

        Every key in rootActivationGate.required must be present in
        `statuses` with exactly the required value. Any missing or
        mismatched check denies routing.
        """
        satisfied: dict[str, str] = {}
        failures: dict[str, str] = {}
        for check, expected in self._required.items():
            actual = statuses.get(check)
            if actual == expected:
                satisfied[check] = actual
            else:
                failures[check] = (
                    f"expected {expected!r}, got {actual!r}" if actual is not None
                    else "missing"
                )
        enabled = not failures
        return GateEvaluation(
            enabled=enabled,
            result=self._gate_result if enabled else GATE_RESULT_DENIED,
            satisfied=satisfied,
            failures=failures,
        )

    def separation_of_duties_check(
        self,
        action: str,
        actor_role: str,
        *,
        co_approver_roles: Iterable[str] = (),
        compliance_status: str | None = None,
    ) -> AuthorizationDecision:
        """Enforce the separationOfDuties rules. Fail-closed.

        Returns AuthorizationDecision(allowed=False, ...) on any violation.
        Unknown actions are denied unless covered by productionPolicy.
        """
        if not self._sod_enabled:
            return AuthorizationDecision(False, "SOD_DISABLED", "separation of duties not enabled")
        if actor_role not in self.roles:
            return AuthorizationDecision(False, "UNKNOWN_ROLE", f"unknown role {actor_role!r}")

        co_approvers = set(co_approver_roles)

        if action == ACTION_ACTIVATE_PRODUCTION_ROUTE:
            if actor_role == "BRYAN_TECHNICAL_LEAD" and "RELEASE_AUTHORITY" not in co_approvers:
                return AuthorizationDecision(
                    False,
                    "TECHNICAL_LEAD_CANNOT_SELF_ACTIVATE",
                    "technical lead cannot activate a production route without Release Authority",
                )
            if "RELEASE_AUTHORITY" not in co_approvers and actor_role != "RELEASE_AUTHORITY":
                return AuthorizationDecision(
                    False,
                    "RELEASE_AUTHORITY_REQUIRED",
                    "production route activation requires Release Authority approval",
                )
            if actor_role == "KORELEDGER_RECONCILIATION":
                return AuthorizationDecision(
                    False,
                    "RECONCILIATION_CANNOT_ACTIVATE_ROUTE",
                    "reconciliation success does not authorize production routing",
                )
            return AuthorizationDecision(True, "RELEASE_AUTHORITY_REQUIRED", "allowed")

        if action == ACTION_CREATE_SETTLEMENT_EVIDENCE:
            if actor_role == "COMPLIANCE_AML":
                return AuthorizationDecision(
                    False,
                    "COMPLIANCE_CANNOT_CREATE_SETTLEMENT_EVIDENCE",
                    "compliance approval is not proof of external settlement",
                )
            return AuthorizationDecision(True, "COMPLIANCE_CANNOT_CREATE_SETTLEMENT_EVIDENCE", "allowed")

        if action == ACTION_APPROVE_RECONCILIATION:
            if actor_role == "BANKING_INTEGRATION":
                return AuthorizationDecision(
                    False,
                    "BANKING_CANNOT_APPROVE_RECONCILIATION",
                    "rail connectivity validation cannot independently approve reconciliation",
                )
            return AuthorizationDecision(True, "BANKING_CANNOT_APPROVE_RECONCILIATION", "allowed")

        if action == ACTION_AUTHORIZE_ROUTE_OVERRIDE:
            if actor_role == "TREASURY_SETTLEMENT" and compliance_status not in (
                "APPROVED",
                "CLEAR",
            ):
                return AuthorizationDecision(
                    False,
                    "TREASURY_CANNOT_OVERRIDE_COMPLIANCE",
                    "treasury cannot bypass KYC/AML/sanctions controls",
                )
            return AuthorizationDecision(True, "TREASURY_CANNOT_OVERRIDE_COMPLIANCE", "allowed")

        if self.is_prohibited_action(action):
            return AuthorizationDecision(
                False,
                "PROHIBITED_AUTOMATIC_ACTION",
                f"{action} is listed in prohibitedAutomaticActions",
            )

        return AuthorizationDecision(False, "UNKNOWN_ACTION", f"unrecognised action {action!r}")

    def authorize_production_activation(
        self,
        actor_role: str,
        *,
        co_approver_roles: Iterable[str] = (),
        gate_statuses: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Combined production-activation decision: gate AND separation of duties.

        Both must pass. Fail-closed on missing gate statuses.
        """
        gate = self.evaluate_activation_gate(gate_statuses or {})
        sod = self.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE,
            actor_role,
            co_approver_roles=co_approver_roles,
        )
        allowed = gate.enabled and sod.allowed
        return {
            "allowed": allowed,
            "result": self._gate_result if allowed else GATE_RESULT_DENIED,
            "gate": {
                "enabled": gate.enabled,
                "result": gate.result,
                "satisfied": gate.satisfied,
                "failures": gate.failures,
            },
            "sod": {"allowed": sod.allowed, "rule": sod.rule, "reason": sod.reason},
        }


def verification_result(rac: BankRootRac) -> dict[str, bool]:
    """Compute the verificationCommand.expectedResult block."""
    cfg = rac._cfg
    pp = cfg["productionPolicy"]
    ep = cfg["errorPolicy"]
    sp = cfg["securityPolicy"]
    return {
        "raciLoaded": True,
        "separationOfDutiesEnabled": cfg["separationOfDuties"]["enabled"] is True,
        "automaticDiscoveryEnabled": pp["automaticBankDiscoveryAllowed"] is True,
        "automaticTrustDisabled": pp["automaticBankTrustAllowed"] is False,
        "automaticProductionActivationDisabled": (
            pp["automaticRouteActivationAllowed"] is False
            and pp["initialProductionRoutingEnabled"] is False
        ),
        "fourEyesApprovalEnabled": sp["fourEyesApprovalRequired"] is True,
        "eventBusErrorsEnabled": bool(ep["eventBus"]["topics"]),
        "teamsErrorRoutingEnabled": bool(ep["teams"]["channels"]),
    }
