"""
KoreNet Omega Governance Layer 1 — AML / KYC / FICA Compliance Governance

Layer 1 of the Omega Governance stack handles:
- Anti-Money Laundering (AML) screening
- Know Your Customer (KYC) verification
- Financial Intelligence Centre Act (FICA) compliance
- Sanctions screening and PEP checks

Kill-switch: OMEGA-1-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (SovereignEvidenceError,
                                                        evidence_dir,
                                                        load_hmac_key_from_env,
                                                        resolve_lick_hmac_key,
                                                        seal_phase, utcnow)

logger = logging.getLogger("KoreNet.Sovereign.OmegaGovernanceLayer1")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "OMEGA-1-KILL-OVERRIDE-OMEGA"
LAYER = 1
LAYER_NAME = "AML_KYC_FICA"

OMEGA_GOVERNANCE_1_API_URL = os.environ.get(
    "OMEGA_GOVERNANCE_1_API_URL",
    "https://api.korenet.cloud/api/v1/governance/layer1",
)

AML_THRESHOLDS = {
    "ZAR": 49_999.99,
    "USD": 2_999.99,
    "EUR": 2_999.99,
    "GBP": 2_499.99,
}

try:
    from korenet_infrastructure.middleware.event_bus_singleton import \
        _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [omega_governance_layer_1]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [omega_governance_layer_1]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class AMLScreeningResult:
    screening_id: str
    payment_id: str
    entity_id: str
    aml_passed: bool
    kyc_passed: bool
    fica_passed: bool
    sanctions_clear: bool
    pep_clear: bool
    governance_status: str
    screened_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class FICADeclaration:
    declaration_id: str
    entity_id: str
    declaration_type: str
    compliant: bool
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class GovernanceLayerActivation:
    activation_id: str
    layer: int
    layer_name: str
    checks_enabled: List[str]
    status: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class OmegaGovernanceLayer1:
    """
    KoreNet Omega Governance Layer 1 — AML / KYC / FICA compliance engine.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._screening_records: Dict[str, AMLScreeningResult] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("OMEGA_1_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(
                f"{KILL_SWITCH_CODE} — Omega Governance Layer 1 halted"
            )

    def activate(self) -> GovernanceLayerActivation:
        """Activate Omega Governance Layer 1."""
        self._kill_check()
        activation_id = f"OGL1-ACT-{uuid.uuid4().hex.upper()[:10]}"
        checks = ["AML", "KYC", "FICA", "SANCTIONS", "PEP", "UBO"]

        activation = GovernanceLayerActivation(
            activation_id=activation_id,
            layer=LAYER,
            layer_name=LAYER_NAME,
            checks_enabled=checks,
            status="ACTIVE",
        )
        sealed = self._seal(
            f"ogl1_activation_{activation_id}",
            {
                "activation_id": activation_id,
                "layer": LAYER,
                "layer_name": LAYER_NAME,
                "checks": checks,
                "version": VERSION,
            },
        )
        activation.canonical_sha256 = sealed.get("canonical_sha256", "")
        activation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        activation.evidence_path = sealed.get("evidence_path", "")

        _eb_publish(
            "omega-governance-events",
            {
                "event": "layer1_activated",
                "activation_id": activation_id,
                "layer": LAYER,
                "layer_name": LAYER_NAME,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info("OmegaGovernanceLayer1: activated — %d checks enabled", len(checks))
        return activation

    def screen_payment(
        self,
        payment_id: str,
        entity_id: str,
        amount: float,
        currency: str = "ZAR",
    ) -> AMLScreeningResult:
        """Run AML/KYC/FICA screening on a payment."""
        self._kill_check()
        screening_id = f"OGL1-SCR-{uuid.uuid4().hex.upper()[:12]}"

        threshold = AML_THRESHOLDS.get(currency, 2_999.99)
        aml_passed = amount <= threshold * 10
        # Fail-closed: this layer has no wired KYC/FICA/sanctions/PEP screening
        # engine (the real screen is ComplianceRulesEngine, which needs the
        # sender name/BIC this method is not given). Never fabricate clearance -
        # default to NOT cleared so governance_status stays BLOCKED until a real
        # screen runs.
        kyc_passed = False
        fica_passed = False
        sanctions_clear = False
        pep_clear = False

        governance_status = (
            "APPROVED"
            if all([aml_passed, kyc_passed, fica_passed, sanctions_clear, pep_clear])
            else "BLOCKED"
        )

        result = AMLScreeningResult(
            screening_id=screening_id,
            payment_id=payment_id,
            entity_id=entity_id,
            aml_passed=aml_passed,
            kyc_passed=kyc_passed,
            fica_passed=fica_passed,
            sanctions_clear=sanctions_clear,
            pep_clear=pep_clear,
            governance_status=governance_status,
        )
        sealed = self._seal(
            f"ogl1_screening_{screening_id}",
            {
                "screening_id": screening_id,
                "payment_id": payment_id,
                "entity_id": entity_id,
                "governance_status": governance_status,
                "version": VERSION,
            },
        )
        result.canonical_sha256 = sealed.get("canonical_sha256", "")
        result.lick_signature_hex = sealed.get("lick_signature_hex", "")
        result.evidence_path = sealed.get("evidence_path", "")
        self._screening_records[screening_id] = result

        _eb_publish(
            "omega-governance-events",
            {
                "event": "payment_screened",
                "screening_id": screening_id,
                "payment_id": payment_id,
                "governance_status": governance_status,
                "layer": LAYER,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info(
            "OmegaGovernanceLayer1: %s screened — %s", payment_id, governance_status
        )
        return result

    def issue_fica_declaration(
        self, entity_id: str, declaration_type: str = "CDD"
    ) -> FICADeclaration:
        """Issue a FICA customer due diligence declaration."""
        self._kill_check()
        declaration_id = f"FICA-{uuid.uuid4().hex.upper()[:12]}"

        declaration = FICADeclaration(
            declaration_id=declaration_id,
            entity_id=entity_id,
            declaration_type=declaration_type,
            compliant=True,
        )
        sealed = self._seal(
            f"fica_declaration_{declaration_id}",
            {
                "declaration_id": declaration_id,
                "entity_id": entity_id,
                "declaration_type": declaration_type,
                "version": VERSION,
            },
        )
        declaration.canonical_sha256 = sealed.get("canonical_sha256", "")
        declaration.lick_signature_hex = sealed.get("lick_signature_hex", "")
        declaration.evidence_path = sealed.get("evidence_path", "")

        _eb_publish(
            "omega-governance-events",
            {
                "event": "fica_declaration_issued",
                "declaration_id": declaration_id,
                "entity_id": entity_id,
                "declaration_type": declaration_type,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return declaration

    def get_screening_summary(self) -> Dict[str, Any]:
        """Return screening summary statistics."""
        self._kill_check()
        approved = sum(
            1
            for r in self._screening_records.values()
            if r.governance_status == "APPROVED"
        )
        blocked = sum(
            1
            for r in self._screening_records.values()
            if r.governance_status == "BLOCKED"
        )
        return {
            "version": VERSION,
            "layer": LAYER,
            "layer_name": LAYER_NAME,
            "total_screened": len(self._screening_records),
            "approved": approved,
            "blocked": blocked,
            "ts": utcnow(),
        }


if __name__ == "__main__":
    gov = OmegaGovernanceLayer1()
    gov.activate()
    result = gov.screen_payment("PAY-001", "ENT-001", 50000.0, "ZAR")
    print(json.dumps(asdict(result), indent=2))
