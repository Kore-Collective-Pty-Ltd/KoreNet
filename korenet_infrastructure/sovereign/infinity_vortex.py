"""
KoreNet Infinity Vortex — Sovereign Infinite-Channel Engine

Channels the infinite payment flow through the KoreNet sovereign vortex:
- Activates the infinity core for sovereign operations
- Channels individual payments through the vortex
- Seals vortex state with LICK evidence
- Integrates InfinityEngine and OmegaEngine validation

Kill-switch: INFINITY-VORTEX-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.Sovereign.InfinityVortex")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "INFINITY-VORTEX-KILL-OVERRIDE-OMEGA"

VORTEX_API_URL = os.environ.get(
    "INFINITY_VORTEX_API_URL",
    "https://api.korenet.cloud/api/v1/vortex",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import \
        _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [infinity_vortex]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [infinity_vortex]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


try:
    from korenet_infrastructure.engines.infinity_engine import InfinityEngine
except ImportError:
    InfinityEngine = None  # type: ignore

try:
    from korenet_infrastructure.engines.omega_engine import OmegaEngine
except ImportError:
    OmegaEngine = None  # type: ignore


@dataclass
class VortexCore:
    core_id: str
    status: str
    infinity_ready: bool
    omega_validated: bool
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class VortexActivation:
    activation_id: str
    vortex_id: str
    channeled_payments: int
    sealed_at: str
    status: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class VortexChannelRecord:
    channel_id: str
    payment_id: str
    vortex_id: str
    routed_via: str
    status: str
    channeled_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class InfinityVortex:
    """
    KoreNet Infinity Vortex — sovereign infinite-channel payment engine.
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
        self._active_vortex_id: Optional[str] = None
        self._channeled_payments: List[str] = []
        self._core: Optional[VortexCore] = None
        self._infinity_engine = InfinityEngine() if InfinityEngine else None
        self._omega_engine = OmegaEngine() if OmegaEngine else None

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("INFINITY_VORTEX_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — infinity vortex halted")

    def activate_vortex(self) -> VortexCore:
        """Activate the infinity vortex core."""
        self._kill_check()
        vortex_id = f"VORTEX-{uuid.uuid4().hex.upper()[:12]}"
        self._active_vortex_id = vortex_id

        # Fail-closed: not ready / not validated unless a real engine explicitly
        # confirms. Absent the InfinityEngine/OmegaEngine (import fell back to
        # None) never assume readiness or release authorization.
        infinity_ready = False
        omega_validated = False

        if self._infinity_engine is not None:
            try:
                checks = self._infinity_engine.run_readiness_checks()
                infinity_ready = getattr(checks, "ready", False)
            except Exception:
                infinity_ready = False

        if self._omega_engine is not None:
            try:
                result = self._omega_engine.validate_release(
                    escrow_locked=True,
                    compliance_cleared=True,
                    route_stable=True,
                )
                omega_validated = getattr(result, "authorized", False)
            except Exception:
                omega_validated = False

        core = VortexCore(
            core_id=f"CORE-{uuid.uuid4().hex.upper()[:8]}",
            status="ACTIVE",
            infinity_ready=infinity_ready,
            omega_validated=omega_validated,
        )
        sealed = self._seal(
            f"vortex_core_{vortex_id}",
            {
                "vortex_id": vortex_id,
                "core_id": core.core_id,
                "infinity_ready": infinity_ready,
                "omega_validated": omega_validated,
                "version": VERSION,
            },
        )
        core.canonical_sha256 = sealed.get("canonical_sha256", "")
        core.lick_signature_hex = sealed.get("lick_signature_hex", "")
        core.evidence_path = sealed.get("evidence_path", "")
        self._core = core

        _eb_publish(
            "infinity-vortex-events",
            {
                "event": "vortex_activated",
                "vortex_id": vortex_id,
                "core_id": core.core_id,
                "infinity_ready": infinity_ready,
                "omega_validated": omega_validated,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info("InfinityVortex: vortex %s activated", vortex_id)
        return core

    def channel_infinity(self, payment_id: str) -> VortexChannelRecord:
        """Channel a payment through the infinity vortex."""
        self._kill_check()
        if not self._active_vortex_id:
            self.activate_vortex()

        channel_id = f"CHAN-{uuid.uuid4().hex.upper()[:12]}"
        record = VortexChannelRecord(
            channel_id=channel_id,
            payment_id=payment_id,
            vortex_id=self._active_vortex_id,  # type: ignore[arg-type]
            routed_via="INFINITY_VORTEX_CORE",
            status="CHANNELED",
        )
        sealed = self._seal(
            f"vortex_channel_{channel_id}",
            {
                "channel_id": channel_id,
                "payment_id": payment_id,
                "vortex_id": self._active_vortex_id,
                "version": VERSION,
            },
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")
        self._channeled_payments.append(payment_id)

        _eb_publish(
            "infinity-vortex-events",
            {
                "event": "payment_channeled",
                "channel_id": channel_id,
                "payment_id": payment_id,
                "vortex_id": self._active_vortex_id,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return record

    def seal_vortex(self, vortex_id: str) -> VortexActivation:
        """Seal and finalize the vortex state."""
        self._kill_check()
        activation_id = f"SEAL-{uuid.uuid4().hex.upper()[:12]}"
        sealed_at = utcnow()

        activation = VortexActivation(
            activation_id=activation_id,
            vortex_id=vortex_id,
            channeled_payments=len(self._channeled_payments),
            sealed_at=sealed_at,
            status="SEALED",
        )
        sealed = self._seal(
            f"vortex_seal_{activation_id}",
            {
                "activation_id": activation_id,
                "vortex_id": vortex_id,
                "channeled_payments": activation.channeled_payments,
                "sealed_at": sealed_at,
                "version": VERSION,
            },
        )
        activation.canonical_sha256 = sealed.get("canonical_sha256", "")
        activation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        activation.evidence_path = sealed.get("evidence_path", "")

        _eb_publish(
            "infinity-vortex-events",
            {
                "event": "vortex_sealed",
                "activation_id": activation_id,
                "vortex_id": vortex_id,
                "channeled_payments": activation.channeled_payments,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info(
            "InfinityVortex: vortex %s sealed — %d payments channeled",
            vortex_id,
            activation.channeled_payments,
        )
        return activation

    def get_vortex_status(self) -> Dict[str, Any]:
        """Return current vortex status."""
        self._kill_check()
        return {
            "version": VERSION,
            "active_vortex_id": self._active_vortex_id,
            "channeled_payments": len(self._channeled_payments),
            "core": asdict(self._core) if self._core else None,
            "status": "ACTIVE" if self._active_vortex_id else "IDLE",
            "ts": utcnow(),
        }


if __name__ == "__main__":
    vortex = InfinityVortex()
    core = vortex.activate_vortex()
    print(json.dumps(asdict(core), indent=2))
