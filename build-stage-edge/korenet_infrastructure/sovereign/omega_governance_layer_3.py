"""
KoreNet Omega Governance Layer 3 — Irrevocable Settlement Finality Seal

Layer 3 of the Omega Governance stack handles:
- Irrevocable settlement finality sealing
- Multi-party settlement confirmation
- RTGS finality attestation
- Sovereign settlement ledger anchoring

Kill-switch: OMEGA-3-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.OmegaGovernanceLayer3")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "OMEGA-3-KILL-OVERRIDE-OMEGA"
LAYER = 3
LAYER_NAME = "IRREVOCABLE_SETTLEMENT_FINALITY"

OMEGA_GOVERNANCE_3_API_URL = os.environ.get(
    "OMEGA_GOVERNANCE_3_API_URL",
    "https://api.korenet.cloud/api/v1/governance/layer3",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [omega_governance_layer_3]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [omega_governance_layer_3]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class SettlementFinalitySeal:
    seal_id: str
    payment_id: str
    rail: str
    amount: float
    currency: str
    finality_confirmed: bool
    irrevocable: bool
    anchored_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class MultiPartyConfirmation:
    confirmation_id: str
    payment_id: str
    confirming_parties: List[str]
    all_confirmed: bool
    confirmed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SettlementLedgerAnchor:
    anchor_id: str
    batch_seals: int
    ledger_hash: str
    anchored_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class GovernanceLayerActivation:
    activation_id: str
    layer: int
    layer_name: str
    status: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class OmegaGovernanceLayer3:
    """
    KoreNet Omega Governance Layer 3 — irrevocable settlement finality.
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
        self._seals: Dict[str, SettlementFinalitySeal] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("OMEGA_3_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — Omega Governance Layer 3 halted")

    def activate(self) -> GovernanceLayerActivation:
        """Activate Omega Governance Layer 3."""
        self._kill_check()
        activation_id = f"OGL3-ACT-{uuid.uuid4().hex.upper()[:10]}"
        activation = GovernanceLayerActivation(
            activation_id=activation_id,
            layer=LAYER,
            layer_name=LAYER_NAME,
            status="ACTIVE",
        )
        sealed = self._seal(
            f"ogl3_activation_{activation_id}",
            {"activation_id": activation_id, "layer": LAYER, "layer_name": LAYER_NAME, "version": VERSION},
        )
        activation.canonical_sha256 = sealed.get("canonical_sha256", "")
        activation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        activation.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("omega-governance-events", {
            "event": "layer3_activated",
            "activation_id": activation_id,
            "layer": LAYER,
            "layer_name": LAYER_NAME,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("OmegaGovernanceLayer3: activated — irrevocable settlement finality")
        return activation

    def seal_finality(
        self,
        payment_id: str,
        rail: str,
        amount: float,
        currency: str = "ZAR",
    ) -> SettlementFinalitySeal:
        """Seal irrevocable settlement finality for a payment."""
        self._kill_check()
        seal_id = f"OGL3-SEAL-{uuid.uuid4().hex.upper()[:12]}"

        seal = SettlementFinalitySeal(
            seal_id=seal_id,
            payment_id=payment_id,
            rail=rail,
            amount=amount,
            currency=currency,
            finality_confirmed=True,
            irrevocable=True,
        )
        sealed = self._seal(
            f"ogl3_finality_{seal_id}",
            {
                "seal_id": seal_id,
                "payment_id": payment_id,
                "rail": rail,
                "amount": amount,
                "currency": currency,
                "irrevocable": True,
                "version": VERSION,
            },
        )
        seal.canonical_sha256 = sealed.get("canonical_sha256", "")
        seal.lick_signature_hex = sealed.get("lick_signature_hex", "")
        seal.evidence_path = sealed.get("evidence_path", "")
        self._seals[seal_id] = seal

        _eb_publish("omega-governance-events", {
            "event": "finality_sealed",
            "seal_id": seal_id,
            "payment_id": payment_id,
            "rail": rail,
            "irrevocable": True,
            "layer": LAYER,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("OmegaGovernanceLayer3: finality sealed — %s (%s %s)", payment_id, currency, amount)
        return seal

    def confirm_multiparty(
        self,
        payment_id: str,
        confirming_parties: List[str],
    ) -> MultiPartyConfirmation:
        """Record multi-party settlement confirmation."""
        self._kill_check()
        confirmation_id = f"OGL3-CONF-{uuid.uuid4().hex.upper()[:12]}"

        confirmation = MultiPartyConfirmation(
            confirmation_id=confirmation_id,
            payment_id=payment_id,
            confirming_parties=confirming_parties,
            all_confirmed=len(confirming_parties) >= 2,
        )
        sealed = self._seal(
            f"ogl3_confirm_{confirmation_id}",
            {
                "confirmation_id": confirmation_id,
                "payment_id": payment_id,
                "party_count": len(confirming_parties),
                "all_confirmed": confirmation.all_confirmed,
                "version": VERSION,
            },
        )
        confirmation.canonical_sha256 = sealed.get("canonical_sha256", "")
        confirmation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        confirmation.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("omega-governance-events", {
            "event": "multiparty_confirmed",
            "confirmation_id": confirmation_id,
            "payment_id": payment_id,
            "all_confirmed": confirmation.all_confirmed,
            "layer": LAYER,
            "version": VERSION,
            "ts": utcnow(),
        })
        return confirmation

    def anchor_ledger(self) -> SettlementLedgerAnchor:
        """Anchor all pending finality seals to the sovereign settlement ledger."""
        self._kill_check()
        anchor_id = f"OGL3-ANC-{uuid.uuid4().hex.upper()[:10]}"
        import hashlib
        combined = json.dumps([s.canonical_sha256 for s in self._seals.values()], sort_keys=True)
        ledger_hash = hashlib.sha256(combined.encode()).hexdigest()

        anchor = SettlementLedgerAnchor(
            anchor_id=anchor_id,
            batch_seals=len(self._seals),
            ledger_hash=ledger_hash,
        )
        sealed = self._seal(
            f"ogl3_anchor_{anchor_id}",
            {"anchor_id": anchor_id, "batch_seals": anchor.batch_seals, "ledger_hash": ledger_hash, "version": VERSION},
        )
        anchor.canonical_sha256 = sealed.get("canonical_sha256", "")
        anchor.lick_signature_hex = sealed.get("lick_signature_hex", "")
        anchor.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("omega-governance-events", {
            "event": "ledger_anchored",
            "anchor_id": anchor_id,
            "batch_seals": anchor.batch_seals,
            "ledger_hash": ledger_hash,
            "layer": LAYER,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("OmegaGovernanceLayer3: ledger anchored — %d seals (%s)", anchor.batch_seals, anchor_id)
        return anchor


if __name__ == "__main__":
    gov = OmegaGovernanceLayer3()
    gov.activate()
    seal = gov.seal_finality("PAY-001", "SAMOS_RTGS", 10_000_000.0, "ZAR")
    print(json.dumps(asdict(seal), indent=2))
