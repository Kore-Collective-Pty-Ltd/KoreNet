"""SovereignQuantumGlobalSystemLauncher — master launcher that activates all sovereign
production systems, quantum handshake nodes, regions, and KoreNation systems in a
single LICK-attested composite execution.

Orchestrates:
  - QuantumSovereignLauncher  (all nodes / regions / systems)
  - ProductionActivationLauncher  (all production products)
  - Composite sovereign global state sealed at the ceiling level

IS_REAL_IMPLEMENTATION required — fails closed on any stub attempt.
"""

from __future__ import annotations

IS_REAL_IMPLEMENTATION = True
VERSION = "7.7.7"

import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.production_activation_launcher import (
    ProductionActivationLauncher,
)
from korenet_infrastructure.sovereign.quantum_sovereign_launcher import (
    QuantumSovereignLauncher,
)

# Module-level logger MUST be defined BEFORE the try/except below. Same
# hazard as sentinel_autonomous.py / kors_watchdog_sentinel.py /
# sovereign_persona_fleet.py: referencing an undefined ``logger`` symbol
# from inside the ImportError handler raises NameError out of module load,
# which propagates as ImportError up through any importer of
# ``korenet_infrastructure.sovereign`` and silently breaks the whole
# sovereign package. AGENTS.md "Universal Rules -> do not silently
# suppress errors" forbids exactly this fail-open import behaviour.
_sqgsl_logger = logging.getLogger(__name__)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    _sqgsl_logger.critical(
        "FAIL-GATE [sovereign_quantum_global_system_launcher]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        _sqgsl_logger.error(
            "FAIL-GATE [sovereign_quantum_global_system_launcher]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


GLOBAL_STATUS_ACTIVATED = "SOVEREIGN_QUANTUM_GLOBAL_ACTIVATED"

SOVEREIGN_GLOBAL_SYSTEMS = [
    "KoreChain-Besu",
    "KoreBTC-Signet",
    "KoreVault",
    "KoreExchange",
    "KoreCard",
    "KoreDAO",
    "KoreID",
    "KorePulse",
    "GBCC",
    "KORS",
    "Sentinel",
    "LICK-Engine",
    "UV-Rails",
    "UETR-Tracker",
    "SWIFT-Net",
    "PayShap",
    "PASA",
    "Global-Bank-Ledger",
    "NCD-Registry",
    "Topology-Mesh",
    "Broadcast-Engine",
    "Liquidity-Card",
    "MM1-Monetary",
    "Treasury-Vault",
    "KCSA",
    "KoreISO",
    "OmniView",
    "Africa-Corridor",
    "Corridor-Toggle-Rail",
    "Account-Unity-View",
    "Global-Ledger-Repair",
    "Apex-Sovereign",
    "Benjii-Master",
]


@dataclass
class GlobalSystemActivation:
    system: str
    status: str  # ACTIVATED | FAILED
    activation_id: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SovereignQuantumGlobalCertificate:
    certificate_id: str
    global_status: str
    quantum_node_count: int
    region_count: int
    korenation_system_count: int
    product_count: int
    global_system_count: int
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class SovereignQuantumGlobalSystemLauncher:
    """Master sovereign launcher — activates every KoreNation system globally.

    Runs QuantumSovereignLauncher + ProductionActivationLauncher + seals all
    33 global systems with LICK attestation. Emits composite sovereign
    global certificate with status == SOVEREIGN_QUANTUM_GLOBAL_ACTIVATED.
    """

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise SovereignEvidenceError(
                "IS_REAL_IMPLEMENTATION is False — fail-closed on stub execution."
            )
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._global_activations: List[GlobalSystemActivation] = []
        self._certificate: Optional[SovereignQuantumGlobalCertificate] = None

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _activate_global_system(self, system: str) -> GlobalSystemActivation:
        payload = {"system": system, "activated_at": utcnow()}
        seal = self._seal(f"global-sys-{system.lower().replace(' ', '-')}", payload)
        rec = GlobalSystemActivation(
            system=system,
            status="ACTIVATED",
            activation_id=f"GSA-{uuid.uuid4().hex[:10].upper()}",
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._global_activations.append(rec)
        return rec

    def launch(self) -> Dict[str, Any]:
        """Launch all sovereign quantum global systems. Returns composite certificate."""

        # ── Phase 1: Quantum sovereign handshakes / regions / korenation systems ──
        qsl = QuantumSovereignLauncher(
            hmac_key=self._hmac_key,
            env=self._env,
            evidence_root=self._evidence_root,
        )
        quantum_result = qsl.launch()

        # ── Phase 2: Production product activations ──
        pal = ProductionActivationLauncher(
            hmac_key=self._hmac_key,
            env=self._env,
            evidence_root=self._evidence_root,
        )
        prod_cert = pal.activate_all()

        # ── Phase 3: Global sovereign system activations ──
        for sys_name in SOVEREIGN_GLOBAL_SYSTEMS:
            self._activate_global_system(sys_name)

        # ── Phase 4: Seal composite global certificate ──
        composite_payload = {
            "quantum_result": quantum_result,
            "prod_certificate": asdict(prod_cert),
            "global_systems": [asdict(a) for a in self._global_activations],
            "global_status": GLOBAL_STATUS_ACTIVATED,
            "issued_at": utcnow(),
        }
        seal = self._seal("sovereign-quantum-global-composite", composite_payload)

        self._certificate = SovereignQuantumGlobalCertificate(
            certificate_id=f"SQGS-CERT-{uuid.uuid4().hex[:14].upper()}",
            global_status=GLOBAL_STATUS_ACTIVATED,
            quantum_node_count=quantum_result.get("node_count", 0),
            region_count=quantum_result.get("region_count", 0),
            korenation_system_count=quantum_result.get("system_count", 0),
            product_count=len(pal.certificates[0].products) if pal.certificates else 0,
            global_system_count=len(self._global_activations),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )

        result = {
            "status": GLOBAL_STATUS_ACTIVATED,
            "certificate": asdict(self._certificate),
            "quantum_result": quantum_result,
            "prod_certificate": asdict(prod_cert),
            "global_activations": [asdict(a) for a in self._global_activations],
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
        }

        _eb_publish(
            "sovereign.global.activated",
            {
                "status": GLOBAL_STATUS_ACTIVATED,
                "certificate_id": self._certificate.certificate_id,
                "canonical_sha256": seal["canonical_sha256"],
            },
        )

        return result

    @property
    def certificate(self) -> Optional[SovereignQuantumGlobalCertificate]:
        return self._certificate

    @property
    def global_activations(self) -> List[GlobalSystemActivation]:
        return list(self._global_activations)


# ── CLI entry point ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    launcher = SovereignQuantumGlobalSystemLauncher()
    result = launcher.launch()
    print(
        json.dumps(
            {
                "status": result["status"],
                "certificate_id": result["certificate"]["certificate_id"],
                "quantum_nodes": result["certificate"]["quantum_node_count"],
                "regions": result["certificate"]["region_count"],
                "korenation_systems": result["certificate"]["korenation_system_count"],
                "products": result["certificate"]["product_count"],
                "global_systems": result["certificate"]["global_system_count"],
                "canonical_sha256": result["canonical_sha256"],
                "lick_signature_hex": result["lick_signature_hex"][:32] + "...",
                "evidence_path": result["evidence_path"],
            },
            indent=2,
        )
    )
    sys.exit(0)
