"""Loader for the KORENET_SETTLEMENT_ROOT_HANDOFF spec.

The spec is the source of truth for statuses, required evidence, workflow
states, activation rules, payment-instruction requirements, reconciliation
policy, event-bus topics, Teams routing and security rules.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_SPEC_PATH = Path(__file__).resolve().parent / "spec" / "korenet_settlement_root_handoff.json"


@dataclass
class HandoffSpec:
    raw: Dict[str, Any]

    @property
    def configuration_type(self) -> str:
        return str(self.raw.get("configurationType", ""))

    @property
    def handoff(self) -> Dict[str, Any]:
        return dict(self.raw.get("handoff", {}))

    @property
    def production_activation_authorized(self) -> bool:
        return bool(self.handoff.get("productionActivationAuthorized", False))

    @property
    def deployment_approval_required(self) -> bool:
        return bool(self.handoff.get("deploymentApprovalRequired", True))

    @property
    def settlement_roots(self) -> List[Dict[str, Any]]:
        return list(self.raw.get("settlementRoots", []))

    @property
    def bank_verification(self) -> Dict[str, Any]:
        return dict(self.raw.get("bankVerification", {}))

    @property
    def allowed_bank_statuses(self) -> List[str]:
        return list(self.bank_verification.get("allowedBankStatuses", []))

    @property
    def required_evidence(self) -> List[str]:
        return list(self.bank_verification.get("requiredEvidence", []))

    @property
    def compliance_controls(self) -> Dict[str, Any]:
        return dict(self.raw.get("complianceControls", {}))

    @property
    def blocking_statuses(self) -> List[str]:
        return list(self.compliance_controls.get("blockingStatuses", []))

    @property
    def workflow_states(self) -> List[str]:
        return list(self.raw.get("workflow", {}).get("states", []))

    @property
    def terminal_states(self) -> List[str]:
        return list(self.raw.get("workflow", {}).get("terminalStates", []))

    @property
    def manual_status_override_allowed(self) -> bool:
        return bool(self.raw.get("workflow", {}).get("manualStatusOverrideAllowed", False))

    @property
    def activation_rules(self) -> Dict[str, List[str]]:
        return dict(self.raw.get("activationRules", {}))

    @property
    def payment_instruction(self) -> Dict[str, Any]:
        return dict(self.raw.get("paymentInstruction", {}))

    @property
    def required_instruction_fields(self) -> List[str]:
        return list(self.payment_instruction.get("requiredFields", []))

    @property
    def amount_rules(self) -> Dict[str, Any]:
        return dict(self.payment_instruction.get("amountRules", {}))

    @property
    def routing_policy(self) -> Dict[str, Any]:
        return dict(self.payment_instruction.get("routingPolicy", {}))

    @property
    def settlement_evidence(self) -> Dict[str, Any]:
        return dict(self.raw.get("settlementEvidence", {}))

    @property
    def reconciliation(self) -> Dict[str, Any]:
        return dict(self.raw.get("reconciliation", {}))

    @property
    def event_bus(self) -> Dict[str, Any]:
        return dict(self.raw.get("eventBus", {}))

    @property
    def event_topics(self) -> Dict[str, str]:
        return dict(self.event_bus.get("topics", {}))

    @property
    def required_event_fields(self) -> List[str]:
        return list(self.event_bus.get("requiredEventFields", []))

    @property
    def error_policy(self) -> Dict[str, Any]:
        return dict(self.event_bus.get("errorPolicy", {}))

    @property
    def teams_routing(self) -> Dict[str, Any]:
        return dict(self.raw.get("teamsRouting", {}))

    @property
    def teams_channels(self) -> Dict[str, str]:
        return dict(self.teams_routing.get("channels", {}))

    @property
    def teams_message_policy(self) -> Dict[str, Any]:
        return dict(self.teams_routing.get("messagePolicy", {}))

    @property
    def security(self) -> Dict[str, Any]:
        return dict(self.raw.get("security", {}))

    @property
    def prohibited_data(self) -> List[str]:
        return list(self.security.get("prohibitedData", []))

    @property
    def final_instruction(self) -> Dict[str, Any]:
        return dict(self.raw.get("finalInstruction", {}))

    def with_overrides(self, overrides: Optional[Dict[str, Any]] = None) -> "HandoffSpec":
        raw = copy.deepcopy(self.raw)
        for key, value in (overrides or {}).items():
            if isinstance(value, dict) and isinstance(raw.get(key), dict):
                raw[key] = _deep_merge(raw[key], value)
            else:
                raw[key] = value
        return HandoffSpec(raw)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_spec(path: Optional[Path] = None) -> HandoffSpec:
    p = Path(path) if path else DEFAULT_SPEC_PATH
    with open(p, "r", encoding="utf-8") as fh:
        return HandoffSpec(json.load(fh))
