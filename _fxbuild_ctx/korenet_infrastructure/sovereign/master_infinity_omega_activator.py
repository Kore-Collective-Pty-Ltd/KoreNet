"""
KoreNet Master Infinity Omega Activator

The supreme activation orchestrator — imports ALL sovereign systems and
activates them concurrently via ThreadPoolExecutor(50).

Activation sequence:
1. Omega Governance Layers 1/2/3
2. Banking rail connectors (ZIG, Euroclear, Clearstream, Investec, ABSA, FNB)
3. Compliance, Validation, Licensing, Treasury
4. Vault Orchestrator + Master Vault Sync
5. KoreID, KoreRouter, KoreOracle, KoreNow, KoreOrchestrator
6. KoreISO SuperPak, KoreNext
7. Satellite Network, Infinity Vortex, Omega777 Global Mesh, Global Infinity Mesh
8. Apex Sovereign Orchestrator

Kill-switch: MASTER-INFINITY-OMEGA-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.MasterInfinityOmegaActivator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "MASTER-INFINITY-OMEGA-KILL-OVERRIDE-OMEGA"
CONCURRENT_WORKERS = 50

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
        _emergency_eh_publish as _eh_emergency,
    )
except ImportError as _mioa_import_err:
    logger.critical(
        "FAIL-GATE [master_infinity_omega_activator]: event_bus_singleton import failed — "
        "activation events will NOT be published. Error: %s",
        _mioa_import_err,
    )
    import json as _json_mioa
    import os as _os_mioa
    _conn_mioa = _os_mioa.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
    _hub_mioa = _os_mioa.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
    if _conn_mioa:
        try:
            from azure.eventhub import EventHubProducerClient as _P_m, EventData as _D_m  # type: ignore
            _pl_m = _json_mioa.dumps({
                "event_type": "MASTER_ACTIVATOR_IMPORT_FAILURE",
                "severity": "CRITICAL",
                "error": str(_mioa_import_err),
                "source": "master_infinity_omega_activator",
            }).encode()
            with _P_m.from_connection_string(_conn_mioa, eventhub_name=_hub_mioa) as _c_m:
                _b_m = _c_m.create_batch()
                _b_m.add(_D_m(_pl_m))
                _c_m.send_batch(_b_m)
        except Exception:
            pass  # Absolute last-resort EH emit — cannot log further here

    def _eb_publish(topic: str, payload: dict) -> None:
        logger.error(
            "FAIL-GATE [master_infinity_omega_activator]: _eb_publish dropped topic=%s "
            "(event_bus_singleton unavailable)",
            topic,
        )

    def _eh_emergency(event_type: str, details: dict) -> None:  # type: ignore[misc]
        pass


@dataclass
class SystemActivationResult:
    system: str
    activated: bool
    error: Optional[str]
    activated_at: str = field(default_factory=utcnow)


@dataclass
class MasterActivationReport:
    activation_id: str
    total_systems: int
    activated: int
    failed: int
    status: str
    results: List[SystemActivationResult] = field(default_factory=list)
    completed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


def _safe_activate(name: str, fn: Callable) -> SystemActivationResult:
    """Wrap an activation call — never propagate exceptions."""
    try:
        fn()
        return SystemActivationResult(system=name, activated=True, error=None)
    except Exception as exc:
        logger.error("MasterInfinityOmegaActivator: %s FAILED — %s", name, exc)
        _eb_publish("korenet-infrastructure-errors", {
            "event_type": "SOVEREIGN_SYSTEM_ACTIVATION_FAILED",
            "severity": "ERROR",
            "system": name,
            "error": str(exc),
            "error_type": type(exc).__name__,
            "source": "master_infinity_omega_activator._safe_activate",
        })
        return SystemActivationResult(system=name, activated=False, error=str(exc))


class MasterInfinityOmegaActivator:
    """
    KoreNet Master Infinity Omega Activator — activates ALL sovereign systems.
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

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("MASTER_INFINITY_OMEGA_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — MasterInfinityOmegaActivator HALTED")

    def _build_activation_tasks(self) -> Dict[str, Callable]:
        """Build the activation task map for all sovereign systems."""
        tasks: Dict[str, Callable] = {}

        # --- Omega Governance ---
        try:
            from korenet_infrastructure.sovereign.omega_governance_layer_1 import OmegaGovernanceLayer1
            l1 = OmegaGovernanceLayer1(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["OmegaGovernanceLayer1"] = l1.activate
        except ImportError as e:
            logger.warning("Optional sovereign module OmegaGovernanceLayer1 unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.omega_governance_layer_2 import OmegaGovernanceLayer2
            l2 = OmegaGovernanceLayer2(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["OmegaGovernanceLayer2"] = l2.activate
        except ImportError as e:
            logger.warning("Optional sovereign module OmegaGovernanceLayer2 unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.omega_governance_layer_3 import OmegaGovernanceLayer3
            l3 = OmegaGovernanceLayer3(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["OmegaGovernanceLayer3"] = l3.activate
        except ImportError as e:
            logger.warning("Optional sovereign module OmegaGovernanceLayer3 unavailable: %s", e)

        # --- Compliance / Validation / Licensing / Treasury ---
        try:
            from korenet_infrastructure.sovereign.compliance_orchestrator import ComplianceOrchestrator
            comp = ComplianceOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["ComplianceOrchestrator"] = lambda: comp.run_full_compliance("BOOT-CHECK")
        except ImportError as e:
            logger.warning("Optional sovereign module ComplianceOrchestrator unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.licensing_orchestrator import LicensingOrchestrator
            lic = LicensingOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["LicensingOrchestrator"] = lic.bootstrap_all_rails
        except ImportError as e:
            logger.warning("Optional sovereign module LicensingOrchestrator unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.treasury_orchestrator import TreasuryOrchestrator
            treas = TreasuryOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["TreasuryOrchestrator"] = treas.take_snapshot
        except ImportError as e:
            logger.warning("Optional sovereign module TreasuryOrchestrator unavailable: %s", e)

        # --- Vault ---
        try:
            from korenet_infrastructure.sovereign.master_vault_sync import MasterVaultSync
            mvs = MasterVaultSync(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["MasterVaultSync"] = mvs.sync_all_nodes
        except ImportError as e:
            logger.warning("Optional sovereign module MasterVaultSync unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator
            vo = VaultOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["VaultOrchestrator"] = vo.audit
        except ImportError as e:
            logger.warning("Optional sovereign module VaultOrchestrator unavailable: %s", e)

        # --- Identity / Routing / Oracle / Now / Orchestrator ---
        try:
            from korenet_infrastructure.sovereign.koreid_service import KoreIDService
            kid = KoreIDService(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreIDService"] = lambda: kid.issue_identity("BOOT-ENTITY", "SOVEREIGN_NODE")
        except ImportError as e:
            logger.warning("Optional sovereign module KoreIDService unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.kore_router import KoreRouter
            kr = KoreRouter(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreRouter"] = lambda: kr.route_payment("BOOT-PAY", "SBZAZAJJXXX", "FIRNZAJJXXX", 1.0, "ZAR")
        except ImportError as e:
            logger.warning("Optional sovereign module KoreRouter unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.kore_oracle import KoreOracle
            oracle = KoreOracle(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreOracle"] = lambda: oracle.publish_data_point("ZAR_USD", 0.054, "ZAR", "BOOT")
        except ImportError as e:
            logger.warning("Optional sovereign module KoreOracle unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.kore_now import KoreNow
            now = KoreNow(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreNow"] = lambda: now.publish("BOOT", {"status": "OK"}, "system-boot")
        except ImportError as e:
            logger.warning("Optional sovereign module KoreNow unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.kore_orchestrator import KoreOrchestrator
            ko = KoreOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreOrchestrator"] = lambda: ko.orchestrate_payment("BOOT-PAY", "SAMOS_RTGS")
        except ImportError as e:
            logger.warning("Optional sovereign module KoreOrchestrator unavailable: %s", e)

        # --- ISO / KoreNext ---
        try:
            from korenet_infrastructure.sovereign.koreiso_superpak import KoreISOSuperPak
            iso = KoreISOSuperPak(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreISOSuperPak"] = iso.activate_superpak
        except ImportError as e:
            logger.warning("Optional sovereign module KoreISOSuperPak unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.korenext import KoreNext
            kn = KoreNext(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["KoreNext"] = kn.activate_korenext
        except ImportError as e:
            logger.warning("Optional sovereign module KoreNext unavailable: %s", e)

        # --- Mesh / Satellite ---
        try:
            from korenet_infrastructure.sovereign.satellite_network import SatelliteNetwork
            sat = SatelliteNetwork(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["SatelliteNetwork"] = sat.bootstrap_orbital_mesh
        except ImportError as e:
            logger.warning("Optional sovereign module SatelliteNetwork unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.infinity_vortex import InfinityVortex
            vortex = InfinityVortex(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["InfinityVortex"] = lambda: vortex.activate_vortex("MASTER-BOOT")
        except ImportError as e:
            logger.warning("Optional sovereign module InfinityVortex unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.omega777_global_mesh import Omega777GlobalMesh
            o777 = Omega777GlobalMesh(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["Omega777GlobalMesh"] = o777.activate_global_mesh
        except ImportError as e:
            logger.warning("Optional sovereign module Omega777GlobalMesh unavailable: %s", e)

        try:
            from korenet_infrastructure.sovereign.global_infinity_mesh import GlobalInfinityMesh
            gim = GlobalInfinityMesh(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["GlobalInfinityMesh"] = gim.activate_mesh
        except ImportError as e:
            logger.warning("Optional sovereign module GlobalInfinityMesh unavailable: %s", e)

        # --- Apex Orchestrator ---
        try:
            from korenet_infrastructure.sovereign.apex_sovereign_orchestrator import ApexSovereignOrchestrator
            apex = ApexSovereignOrchestrator(hmac_key=self._hmac_key, evidence_root=self._evidence_root)
            tasks["ApexSovereignOrchestrator"] = lambda: apex.activate()
        except ImportError as e:
            logger.warning("Optional sovereign module ApexSovereignOrchestrator unavailable: %s", e)

        return tasks

    def activate_all(self) -> MasterActivationReport:
        """Activate ALL sovereign systems concurrently."""
        self._kill_check()
        activation_id = f"MIOA-{uuid.uuid4().hex.upper()[:12]}"
        logger.info("MasterInfinityOmegaActivator: beginning full sovereign activation — %s", activation_id)

        tasks = self._build_activation_tasks()
        results: List[SystemActivationResult] = []

        with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
            futures = {
                executor.submit(_safe_activate, name, fn): name
                for name, fn in tasks.items()
            }
            for future in as_completed(futures):
                results.append(future.result())

        activated = sum(1 for r in results if r.activated)
        failed = len(results) - activated
        status = "FULLY_ACTIVE" if failed == 0 else "PARTIALLY_ACTIVE" if activated > 0 else "FAILED"

        report = MasterActivationReport(
            activation_id=activation_id,
            total_systems=len(results),
            activated=activated,
            failed=failed,
            status=status,
            results=results,
        )
        sealed = self._seal(
            f"master_activation_{activation_id}",
            {
                "activation_id": activation_id,
                "total_systems": report.total_systems,
                "activated": activated,
                "failed": failed,
                "status": status,
                "version": VERSION,
            },
        )
        report.canonical_sha256 = sealed.get("canonical_sha256", "")
        report.lick_signature_hex = sealed.get("lick_signature_hex", "")
        report.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("master-activation-events", {
            "event": "master_activation_complete",
            "activation_id": activation_id,
            "total_systems": report.total_systems,
            "activated": activated,
            "failed": failed,
            "status": status,
            "version": VERSION,
            "ts": utcnow(),
        })

        logger.info(
            "MasterInfinityOmegaActivator: %s — %d/%d systems active",
            status, activated, report.total_systems,
        )
        for r in sorted(results, key=lambda x: x.system):
            symbol = "✓" if r.activated else "✗"
            logger.info("  [%s] %s%s", symbol, r.system, f" — {r.error}" if r.error else "")

        return report


if __name__ == "__main__":
    activator = MasterInfinityOmegaActivator()
    report = activator.activate_all()
    print(f"\nActivation complete: {report.status}")
    print(f"  {report.activated}/{report.total_systems} systems active")
    print(f"  Activation ID: {report.activation_id}")
    print(f"  LICK: {report.lick_signature_hex[:16]}...")
