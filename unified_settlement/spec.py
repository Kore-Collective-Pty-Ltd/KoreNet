"""Loader for the ISO20022-DLT-UNIFIED-SETTLEMENT-001 fix spec."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_SPEC_PATH = Path(__file__).resolve().parent / "spec" / "iso20022_dlt_unified_settlement_001.json"


@dataclass
class SettlementSpec:
    raw: Dict[str, Any]

    @property
    def fix_id(self) -> str:
        return str(self.raw.get("fixId", ""))

    @property
    def schema_version(self) -> str:
        return str(self.raw.get("schemaVersion", ""))

    @property
    def supported_origins(self) -> List[str]:
        return list(self.raw["scope"]["supportedOrigins"])

    @property
    def supported_message_scope(self) -> List[str]:
        return list(self.raw["scope"]["supportedMessageScope"])

    @property
    def production_activation(self) -> bool:
        return bool(self.raw["scope"].get("productionActivation", False))

    @property
    def real_funds_allowed(self) -> bool:
        return bool(self.raw["scope"].get("realFundsAllowedUntilApproved", False))

    @property
    def live_fire_activation(self) -> Dict[str, Any]:
        return dict(self.raw["scope"].get("liveFireActivation", {}))

    def actor_has_live_fire(self, actor: Optional[str]) -> bool:
        """True when the named agent identity is granted live-fire production
        activation by the owner-scoped liveFireActivation policy."""
        lf = self.live_fire_activation
        if not lf.get("enabled") or not actor:
            return False
        allowed = {str(a).upper().replace(" ", "_") for a in lf.get("actors", [])}
        return str(actor).upper().replace(" ", "_") in allowed

    def actor_has_production_activation(self, actor: Optional[str]) -> bool:
        if self.production_activation:
            return True
        return self.actor_has_live_fire(actor) and bool(
            self.live_fire_activation.get("productionActivation"))

    def actor_has_submission(self, actor: Optional[str]) -> bool:
        if self.payment_submission.get("enabled", False):
            return True
        return self.actor_has_live_fire(actor) and bool(
            self.live_fire_activation.get("paymentSubmissionEnabled"))

    @property
    def party_rules(self) -> Dict[str, Any]:
        return dict(self.raw["partyResolution"]["rules"])

    @property
    def beneficiary_verification(self) -> Dict[str, Any]:
        return dict(self.raw["beneficiaryVerification"])

    @property
    def idempotency(self) -> Dict[str, Any]:
        return dict(self.raw["idempotency"])

    @property
    def bank_root_resolution(self) -> Dict[str, Any]:
        return dict(self.raw["bankRootResolution"])

    @property
    def authorization(self) -> Dict[str, Any]:
        return dict(self.raw["authorization"])

    @property
    def routing(self) -> Dict[str, Any]:
        return dict(self.raw["routing"])

    @property
    def payment_submission(self) -> Dict[str, Any]:
        return dict(self.raw["paymentSubmission"])

    @property
    def bank_settlement(self) -> Dict[str, Any]:
        return dict(self.raw["bankSettlement"])

    @property
    def dlt_settlement(self) -> Dict[str, Any]:
        return dict(self.raw["dltSettlement"])

    @property
    def unified_states(self) -> List[str]:
        return list(self.raw["unifiedSettlementStateMachine"])

    @property
    def dlt_states(self) -> List[str]:
        return list(self.raw["dltSettlement"]["stateMachine"])

    @property
    def settlement_rules(self) -> Dict[str, Any]:
        return dict(self.raw["settlementRules"])

    @property
    def external_evidence(self) -> Dict[str, Any]:
        return dict(self.raw["externalSettlementEvidence"])

    @property
    def reconciliation(self) -> Dict[str, Any]:
        return dict(self.raw["reconciliation"])

    @property
    def blocking_rules(self) -> List[str]:
        return list(self.raw["blockingRules"])

    @property
    def error_handling(self) -> Dict[str, Any]:
        return dict(self.raw["errorHandling"])

    @property
    def security(self) -> Dict[str, Any]:
        return dict(self.raw["security"])

    @property
    def message_handling(self) -> Dict[str, Any]:
        return dict(self.raw["messageHandling"])

    def with_overrides(self, overrides: Optional[Dict[str, Any]] = None) -> "SettlementSpec":
        """Return a spec copy with deep-merged overrides (used by tests/gates)."""
        import copy

        raw = copy.deepcopy(self.raw)
        for key, value in (overrides or {}).items():
            if isinstance(value, dict) and isinstance(raw.get(key), dict):
                raw[key] = _deep_merge(raw[key], value)
            else:
                raw[key] = value
        return SettlementSpec(raw)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_spec(path: Optional[Path] = None) -> SettlementSpec:
    p = Path(path) if path else DEFAULT_SPEC_PATH
    with open(p, "r", encoding="utf-8") as fh:
        return SettlementSpec(json.load(fh))


def spec_dict(path: Optional[Path] = None) -> Dict[str, Any]:
    return load_spec(path).raw
