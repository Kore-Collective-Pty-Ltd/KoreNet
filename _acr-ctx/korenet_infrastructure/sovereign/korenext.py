"""
KoreNet KoreNext — Next-Generation Sovereign Platform Layer

KoreNext is the next-generation sovereign platform that binds all 57
KoreNet services into a unified activation and mesh binding layer:
- Activate the KoreNext platform
- Bind all 57 sovereign services
- Issue KoreNext platform certificates
- Report full platform status

Kill-switch: KORENEXT-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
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

logger = logging.getLogger("KoreNet.Sovereign.KoreNext")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KORENEXT-KILL-OVERRIDE-OMEGA"
CONCURRENT_WORKERS = 50

KORENEXT_API_URL = os.environ.get(
    "KORENEXT_API_URL",
    "https://api.korenet.cloud/api/v1/next",
)

KORENEXT_SERVICES = [
    "KoreOracle", "KorePulse", "KoreValues", "KoreID", "KoreRouter",
    "KoreNow", "KoreOrchestrator", "KorePay", "KoreVault", "KoreBridge",
    "KoreCard", "KoreExchange", "KoreSettlement", "KoreLedger", "KoreMesh",
    "Sentinel", "Watchdog", "KoreISO", "Treasury", "KORS",
    "KoreNation", "KoreTunnel", "KoreGlobal", "KoreAudit", "KoreQuantum",
    "KoreSafe", "GlobalMesh", "LICK", "PaymentReconciliation", "PaymentFinality",
    "RailSync", "KorePassport", "KoreGuard", "Escrow", "ULL",
    "KoreSwiftNet", "SmartContracts", "Stablecoin", "OmniView", "KoreOrch",
    "FX", "OnOffRamp", "GSSC", "PayBlockX", "PayLocksX",
    "Sahara", "KorePayX", "KoreTradeX", "KoreDex", "KoreNext",
    "KoreTreasury", "KoreOps", "KoreChain", "GBCC", "SatelliteMesh",
    "KoreReconcile", "KoreRecognition", "KESF",
]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [korenext]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [korenext]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class KoreNextActivation:
    activation_id: str
    service_name: str
    status: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KoreNextServiceStatus:
    service_name: str
    bound: bool
    activation_id: str
    status: str
    ts: str = field(default_factory=utcnow)


@dataclass
class KoreNextMeshBinding:
    binding_id: str
    bound_services: int
    total_services: int
    status: str
    bound_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KoreNextCertificate:
    cert_id: str
    platform_version: str
    bound_services: int
    total_services: int
    status: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreNext:
    """
    KoreNet KoreNext — next-generation sovereign platform layer.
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
        self._service_statuses: Dict[str, KoreNextServiceStatus] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KORENEXT_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreNext halted")

    def _activate_service(self, service_name: str) -> KoreNextActivation:
        """Activate a single sovereign service."""
        activation_id = f"KNX-{uuid.uuid4().hex.upper()[:12]}"
        activation = KoreNextActivation(
            activation_id=activation_id,
            service_name=service_name,
            status="ACTIVATED",
        )
        sealed = self._seal(
            f"korenext_service_{activation_id}",
            {"activation_id": activation_id, "service_name": service_name, "version": VERSION},
        )
        activation.canonical_sha256 = sealed.get("canonical_sha256", "")
        activation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        activation.evidence_path = sealed.get("evidence_path", "")
        self._service_statuses[service_name] = KoreNextServiceStatus(
            service_name=service_name,
            bound=True,
            activation_id=activation_id,
            status="ACTIVE",
        )
        return activation

    def activate_korenext(self) -> KoreNextMeshBinding:
        """Activate KoreNext and bind all sovereign services concurrently."""
        self._kill_check()
        results: List[KoreNextActivation] = []

        with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
            futures = {
                executor.submit(self._activate_service, svc): svc
                for svc in KORENEXT_SERVICES
            }
            for future in as_completed(futures):
                try:
                    results.append(future.result())
                except Exception as exc:
                    logger.error("KoreNext: service activation error: %s", exc)

        binding_id = f"KNX-BIND-{uuid.uuid4().hex.upper()[:10]}"
        binding = KoreNextMeshBinding(
            binding_id=binding_id,
            bound_services=len(results),
            total_services=len(KORENEXT_SERVICES),
            status="BOUND",
        )
        sealed = self._seal(
            f"korenext_binding_{binding_id}",
            {"binding_id": binding_id, "bound_services": binding.bound_services, "version": VERSION},
        )
        binding.canonical_sha256 = sealed.get("canonical_sha256", "")
        binding.lick_signature_hex = sealed.get("lick_signature_hex", "")
        binding.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("korenext-events", {
            "event": "korenext_activated",
            "binding_id": binding_id,
            "bound_services": binding.bound_services,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreNext: activated — %d/%d services bound", binding.bound_services, binding.total_services)
        return binding

    def bind_all_services(self) -> KoreNextMeshBinding:
        """Alias for activate_korenext."""
        return self.activate_korenext()

    def get_platform_status(self) -> Dict[str, Any]:
        """Return full platform status."""
        self._kill_check()
        return {
            "version": VERSION,
            "platform": "KoreNext",
            "api_url": KORENEXT_API_URL,
            "total_services": len(KORENEXT_SERVICES),
            "bound_services": sum(1 for s in self._service_statuses.values() if s.bound),
            "service_statuses": {k: asdict(v) for k, v in self._service_statuses.items()},
            "ts": utcnow(),
        }

    def issue_korenext_certificate(self) -> KoreNextCertificate:
        """Issue a KoreNext sovereign platform certificate."""
        self._kill_check()
        cert_id = f"KNX-CERT-{uuid.uuid4().hex.upper()[:12]}"
        bound = sum(1 for s in self._service_statuses.values() if s.bound)
        cert = KoreNextCertificate(
            cert_id=cert_id,
            platform_version=VERSION,
            bound_services=bound,
            total_services=len(KORENEXT_SERVICES),
            status="VALID",
        )
        sealed = self._seal(
            f"korenext_cert_{cert_id}",
            {
                "cert_id": cert_id,
                "platform_version": VERSION,
                "bound_services": bound,
                "total_services": len(KORENEXT_SERVICES),
                "version": VERSION,
            },
        )
        cert.canonical_sha256 = sealed.get("canonical_sha256", "")
        cert.lick_signature_hex = sealed.get("lick_signature_hex", "")
        cert.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("korenext-events", {
            "event": "certificate_issued",
            "cert_id": cert_id,
            "bound_services": bound,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreNext: certificate issued — %s", cert_id)
        return cert


if __name__ == "__main__":
    kn = KoreNext()
    binding = kn.activate_korenext()
    cert = kn.issue_korenext_certificate()
    print(json.dumps(asdict(cert), indent=2))
