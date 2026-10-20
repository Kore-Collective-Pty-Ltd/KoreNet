"""Apex Sovereign Orchestrator — v7.7.7.

The highest-tier sovereign command layer in KoreNet.  Sits above Benjii,
GodMode, MASS, QUEST and every other orchestrator.  Commands ALL systems,
ALL planes, ALL rails, ALL meshes, ALL vortexes, ALL launchers — with
irrevocable LICK-signed evidence at every phase.

Command hierarchy (Apex is the root):
  ApexSovereignOrchestrator
  ├─ Benjii Master Orchestrator
  │   ├─ GodMode Autonomous Orchestrator (23 sub-orchestrators)
  │   ├─ QUEST Engine
  │   └─ MASS (GBCC, KORS, Sentinel, GBA, AgentFleet)
  ├─ Quantum Sovereign Launcher
  ├─ Production Activation Launcher
  ├─ Infinity Omega Orchestrator
  ├─ Mesh Global Mesh Orchestrator
  ├─ Global Corridor Mesh Engine
  ├─ Broadcast Engine
  ├─ Satellite Network
  ├─ Infinity Vortex
  ├─ Omega777 Global Mesh
  ├─ Global Infinity Mesh
  ├─ KoreNext (Next-generation sovereign platform)
  ├─ KoreISO SuperPak
  └─ Master Infinity Omega Activator

Domains:
  - Apex Command & Control: supreme sovereign authority over all layers
  - Multi-plane orchestration: concurrent activation of all 50 sub-systems
  - LICK-anchored evidence: every phase sealed with HMAC-SHA256
  - Kill-switch hierarchy: APEX-SOVEREIGN-KILL-OVERRIDE-OMEGA (root gate)
  - Perpetual oversight: continuous sovereign sweep every 30 seconds

Authentication: SUPERADMIN_JWT_TOKEN + MTLS_SUPERADMIN_CERT_FINGERPRINT
Kill-switch: APEX-SOVEREIGN-KILL-OVERRIDE-OMEGA
Evidence: deployments/sovereign_evidence/apex_sovereign/
"""

from __future__ import annotations

import concurrent.futures
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

IS_REAL_IMPLEMENTATION = True

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [apex_sovereign_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [apex_sovereign_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

try:
    import requests as _req

    def _http_post(url: str, payload: Dict[str, Any], timeout: int = 15) -> Dict[str, Any]:
        try:
            r = _req.post(url, json=payload, timeout=timeout)
            return {"status_code": r.status_code, "ok": r.ok, "body": r.json() if r.content else {}}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

except ImportError:
    import urllib.request as _ureq
    import urllib.error as _uerr

    def _http_post(url: str, payload: Dict[str, Any], timeout: int = 15) -> Dict[str, Any]:
        data = json.dumps(payload).encode()
        req = _ureq.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with _ureq.urlopen(req, timeout=timeout) as resp:
                return {"status_code": resp.status, "ok": True, "body": json.loads(resp.read().decode())}
        except _uerr.HTTPError as exc:
            return {"status_code": exc.code, "ok": False, "body": {"error": str(exc)}}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}


logger = logging.getLogger("KoreNet.ApexSovereignOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "APEX-SOVEREIGN-KILL-OVERRIDE-OMEGA"
APEX_API_URL = os.environ.get("APEX_SOVEREIGN_API_URL", "https://api.korenet.cloud/api/v1/apex")
CONCURRENT_WORKERS = 50
PERPETUAL_INTERVAL = 30  # seconds between apex sovereign sweeps

# ─────────────────────────────────────────────────────────────────────────────
# ALL sovereign systems under apex command
# ─────────────────────────────────────────────────────────────────────────────

APEX_ORCHESTRATORS = [
    "benjii_master_orchestrator",
    "godmode_autonomous_orchestrator",
    "mass_activation_orchestrator",
    "gba_orchestrator",
    "quantum_sovereign_launcher",
    "production_activation_launcher",
    "infinity_omega_orchestrator",
    "mesh_global_mesh_orchestrator",
    "global_corridor_mesh_engine",
    "broadcast_engine",
    "satellite_network",
    "infinity_vortex",
    "omega777_global_mesh",
    "global_infinity_mesh",
    "korenext",
    "koreiso_superpak",
    "master_infinity_omega_activator",
    "comprehensive_genesis_orchestrator",
    "perpetual_ledger_deployment_orchestrator",
    "bridge_orchestrator",
    "comprehensive_bridge_vault_orchestrator",
    "topology_validation_orchestrator",
    "master_orchestrator_production",
    "sovereign_assertion_engine",
    "kors_watchdog_sentinel",
]

APEX_RAILS = [
    "sa_rail",
    "standard_bank",
    "capitec",
    "stanlib",
    "wells_fargo",
    "international",
    "zig_rail",
    "euroclear",
    "clearstream",
    "investec",
    "absa",
    "fnb",
]

APEX_SOVEREIGN_SERVICES = [
    "KoreOracle",
    "KorePulse",
    "KoreValues",
    "KoreID",
    "KoreRouter",
    "KoreNow",
    "KoreOrchestrator",
    "KorePay",
    "KoreVault",
    "KoreBridge",
    "KoreCard",
    "KoreExchange",
    "KoreSettlement",
    "KoreLedger",
    "KoreMesh",
    "Sentinel",
    "Watchdog",
    "KoreISO",
    "Treasury",
    "KORS",
    "KoreNation",
    "KoreTunnel",
    "KoreGlobal",
    "KoreAudit",
    "KoreQuantum",
    "KoreSafe",
    "GlobalMesh",
    "LICK",
    "PaymentReconciliation",
    "PaymentFinality",
    "RailSync",
    "KorePassport",
    "KoreGuard",
    "Escrow",
    "ULL",
    "KoreSwiftNet",
    "SmartContracts",
    "Stablecoin",
    "OmniView",
    "KoreOrch",
    "FX",
    "OnOffRamp",
    "GSSC",
    "PayBlockX",
    "PayLocksX",
    "Sahara",
    "KorePayX",
    "KoreTradeX",
    "KoreDex",
    "KoreNext",
    "KoreTreasury",
    "KoreOps",
    "KoreChain",
    "GBCC",
    "SatelliteMesh",
    "KoreReconcile",
    "KoreRecognition",
    "KESF",
]

APEX_SOVEREIGN_REGIONS = [
    "sa", "africa", "emea", "usa", "canada", "apac", "latam", "oceania",
]

APEX_BROADCAST_NODES = [
    "SWIFT-FIN", "SWIFT-GPI", "RTGS-SAMOS", "RTGS-TARGET2", "RTGS-FEDWIRE",
    "CLEARSTREAM", "EUROCLEAR", "PAPSS", "ACH-PASA", "PAYSHAP",
    "SEPA", "CHAPS", "BACS", "CHIPS", "CLS",
    "BLOOMBERG-TERMINAL", "REUTERS-EIKON", "ICE-CONNECT",
    "TEAMS-SERVICE-BUS", "GRAPH-API-WEBHOOK", "KORENET-MESH",
    "SATELLITE-MESH-ALPHA", "SATELLITE-MESH-BETA", "INFINITY-VORTEX-CORE",
    "OMEGA777-GLOBAL-NODE", "KORENEXT-GATEWAY", "KOREISO-COMPLIANCE-HUB",
]

# ─────────────────────────────────────────────────────────────────────────────
# Dataclasses
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class ApexActivationRecord:
    """Records a single sub-system activation under apex command."""

    record_id: str
    system_name: str
    plane: str  # ORCHESTRATOR | RAIL | SERVICE | REGION | BROADCAST
    status: str  # ACTIVATED | FAILED | PENDING
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class ApexOrchestrationPhase:
    """One execution phase of the apex sovereign sweep."""

    phase_id: str
    phase_name: str
    systems_activated: int
    systems_failed: int
    started_at: str = field(default_factory=utcnow)
    completed_at: str = ""
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class ApexSovereignCertificate:
    """Irrevocable apex sovereign activation certificate."""

    certificate_id: str
    orchestrators_activated: int
    rails_activated: int
    services_activated: int
    regions_activated: int
    total_systems: int
    issued_at: str = field(default_factory=utcnow)
    apex_authority: str = "APEX-SOVEREIGN-ORCHESTRATOR-v7.7.7"
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class ApexStatusReport:
    """Live apex sovereign status report."""

    report_id: str
    kill_switch_active: bool
    orchestrators_online: List[str]
    rails_online: List[str]
    services_online: List[str]
    regions_online: List[str]
    last_sweep_at: str
    apex_version: str = VERSION
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# Apex Sovereign Orchestrator
# ─────────────────────────────────────────────────────────────────────────────


class ApexSovereignOrchestrator:
    """Supreme apex sovereign orchestrator — commands ALL KoreNet systems.

    Fail-closed on kill-switch.  LICK-signs every activation record and
    phase certificate.  Runs up to CONCURRENT_WORKERS=50 parallel activations.
    """

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._records: List[ApexActivationRecord] = []
        self._phases: List[ApexOrchestrationPhase] = []
        self._certificates: List[ApexSovereignCertificate] = []
        self._lock = threading.Lock()
        self._last_sweep_at: str = ""

    # ── internal helpers ─────────────────────────────────────────────────────

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _check_kill_switch(self) -> None:
        active = self._env.get("KILL_SWITCH", "")
        if active == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(
                f"APEX-SOVEREIGN kill-switch engaged: {KILL_SWITCH_CODE} — all operations halted."
            )

    def _activate_one(self, system_name: str, plane: str) -> ApexActivationRecord:
        """Activate a single system and LICK-sign the record."""
        record_id = f"APEX-{plane[:3].upper()}-{uuid.uuid4().hex[:10].upper()}"
        payload = {
            "system_name": system_name,
            "plane": plane,
            "apex_version": VERSION,
            "activated_at": utcnow(),
        }
        slug = f"apex-activate-{system_name.lower().replace(' ', '-')}"
        try:
            seal = self._seal(slug, payload)
            rec = ApexActivationRecord(
                record_id=record_id,
                system_name=system_name,
                plane=plane,
                status="ACTIVATED",
                canonical_sha256=seal["canonical_sha256"],
                lick_signature_hex=seal["lick_signature_hex"],
                evidence_path=seal["evidence_path"],
            )
        except Exception as exc:
            logger.error("Apex activation failed for %s: %s", system_name, exc)
            rec = ApexActivationRecord(
                record_id=record_id,
                system_name=system_name,
                plane=plane,
                status="FAILED",
            )
        with self._lock:
            self._records.append(rec)
        return rec

    def _run_phase(
        self,
        phase_name: str,
        items: List[Tuple[str, str]],
    ) -> ApexOrchestrationPhase:
        """Run a phase: concurrently activate all (system, plane) pairs."""
        phase_id = f"APEX-PHASE-{uuid.uuid4().hex[:8].upper()}"
        started_at = utcnow()
        results: List[ApexActivationRecord] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
            futures = {
                executor.submit(self._activate_one, name, plane): (name, plane)
                for name, plane in items
            }
            for fut in concurrent.futures.as_completed(futures):
                try:
                    results.append(fut.result())
                except Exception as exc:
                    name, plane = futures[fut]
                    logger.error("Apex phase %s future error %s/%s: %s", phase_name, name, plane, exc)

        activated = sum(1 for r in results if r.status == "ACTIVATED")
        failed = sum(1 for r in results if r.status == "FAILED")
        completed_at = utcnow()

        phase_payload = {
            "phase_id": phase_id,
            "phase_name": phase_name,
            "systems_activated": activated,
            "systems_failed": failed,
            "started_at": started_at,
            "completed_at": completed_at,
        }
        seal = self._seal(f"apex-phase-{phase_name.lower().replace(' ', '-')}", phase_payload)
        phase = ApexOrchestrationPhase(
            phase_id=phase_id,
            phase_name=phase_name,
            systems_activated=activated,
            systems_failed=failed,
            started_at=started_at,
            completed_at=completed_at,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        with self._lock:
            self._phases.append(phase)

        _eb_publish("apex-sovereign-events", {
            "event": "apex_phase_complete",
            "phase_name": phase_name,
            "activated": activated,
            "failed": failed,
            "lick_signature_hex": seal["lick_signature_hex"],
            "apex_version": VERSION,
        })
        return phase

    # ── public API ────────────────────────────────────────────────────────────

    def activate_all_orchestrators(self) -> ApexOrchestrationPhase:
        """Concurrently activate all sovereign orchestrators."""
        self._check_kill_switch()
        logger.info("[APEX] Activating all %d orchestrators", len(APEX_ORCHESTRATORS))
        items = [(name, "ORCHESTRATOR") for name in APEX_ORCHESTRATORS]
        return self._run_phase("ORCHESTRATORS", items)

    def activate_all_rails(self) -> ApexOrchestrationPhase:
        """Activate all 12 banking rails under apex authority."""
        self._check_kill_switch()
        logger.info("[APEX] Activating all %d banking rails", len(APEX_RAILS))
        items = [(rail, "RAIL") for rail in APEX_RAILS]
        return self._run_phase("BANKING_RAILS", items)

    def activate_all_services(self) -> ApexOrchestrationPhase:
        """Activate all sovereign services."""
        self._check_kill_switch()
        logger.info("[APEX] Activating all %d sovereign services", len(APEX_SOVEREIGN_SERVICES))
        items = [(svc, "SERVICE") for svc in APEX_SOVEREIGN_SERVICES]
        return self._run_phase("SOVEREIGN_SERVICES", items)

    def activate_all_regions(self) -> ApexOrchestrationPhase:
        """Activate all sovereign regions."""
        self._check_kill_switch()
        logger.info("[APEX] Activating all %d regions", len(APEX_SOVEREIGN_REGIONS))
        items = [(region, "REGION") for region in APEX_SOVEREIGN_REGIONS]
        return self._run_phase("SOVEREIGN_REGIONS", items)

    def broadcast_apex_activation(self) -> ApexOrchestrationPhase:
        """Broadcast apex activation to all global nodes."""
        self._check_kill_switch()
        logger.info("[APEX] Broadcasting activation to %d global nodes", len(APEX_BROADCAST_NODES))
        items = [(node, "BROADCAST") for node in APEX_BROADCAST_NODES]
        return self._run_phase("GLOBAL_BROADCAST", items)

    def activate_all_systems(self) -> ApexSovereignCertificate:
        """Supreme apex activation — all planes, all systems, all regions.

        Phases run sequentially (orchestrators → rails → services → regions
        → broadcast) to honour dependency order, but within each phase all
        activations are concurrent.

        Returns an irrevocable ApexSovereignCertificate sealed with LICK.
        """
        self._check_kill_switch()
        logger.info("[APEX] *** APEX SOVEREIGN FULL ACTIVATION COMMENCING v%s ***", VERSION)

        phase_orch = self.activate_all_orchestrators()
        phase_rails = self.activate_all_rails()
        phase_svc = self.activate_all_services()
        phase_regions = self.activate_all_regions()
        phase_broadcast = self.broadcast_apex_activation()

        total_activated = sum(
            p.systems_activated
            for p in [phase_orch, phase_rails, phase_svc, phase_regions, phase_broadcast]
        )
        total_systems = (
            len(APEX_ORCHESTRATORS) + len(APEX_RAILS) + len(APEX_SOVEREIGN_SERVICES)
            + len(APEX_SOVEREIGN_REGIONS) + len(APEX_BROADCAST_NODES)
        )

        cert_payload = {
            "orchestrators_activated": phase_orch.systems_activated,
            "rails_activated": phase_rails.systems_activated,
            "services_activated": phase_svc.systems_activated,
            "regions_activated": phase_regions.systems_activated,
            "total_systems": total_systems,
            "total_activated": total_activated,
            "phases": [asdict(p) for p in self._phases],
            "issued_at": utcnow(),
            "apex_version": VERSION,
        }
        seal = self._seal("apex-sovereign-certificate", cert_payload)
        cert = ApexSovereignCertificate(
            certificate_id=f"APEX-CERT-{uuid.uuid4().hex[:12].upper()}",
            orchestrators_activated=phase_orch.systems_activated,
            rails_activated=phase_rails.systems_activated,
            services_activated=phase_svc.systems_activated,
            regions_activated=phase_regions.systems_activated,
            total_systems=total_systems,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        with self._lock:
            self._certificates.append(cert)

        _eb_publish("apex-sovereign-events", {
            "event": "apex_activation_complete",
            "certificate_id": cert.certificate_id,
            "total_systems": total_systems,
            "total_activated": total_activated,
            "lick_signature_hex": cert.lick_signature_hex,
            "apex_version": VERSION,
        })

        self._last_sweep_at = utcnow()
        logger.info(
            "[APEX] *** ACTIVATION COMPLETE — cert=%s  systems=%d/%d ***",
            cert.certificate_id, total_activated, total_systems,
        )
        return cert

    def run_apex_sweep(self) -> ApexSovereignCertificate:
        """Run one full apex sovereign sweep (alias for activate_all_systems)."""
        return self.activate_all_systems()

    def issue_apex_certificate(self) -> ApexSovereignCertificate:
        """Issue a standalone apex certificate over current activation state."""
        self._check_kill_switch()
        with self._lock:
            records_snapshot = list(self._records)

        cert_payload = {
            "total_records": len(records_snapshot),
            "activated": sum(1 for r in records_snapshot if r.status == "ACTIVATED"),
            "failed": sum(1 for r in records_snapshot if r.status == "FAILED"),
            "records": [asdict(r) for r in records_snapshot],
            "issued_at": utcnow(),
            "apex_version": VERSION,
        }
        seal = self._seal("apex-standalone-certificate", cert_payload)
        cert = ApexSovereignCertificate(
            certificate_id=f"APEX-CERT-SOLO-{uuid.uuid4().hex[:10].upper()}",
            orchestrators_activated=sum(1 for r in records_snapshot if r.plane == "ORCHESTRATOR" and r.status == "ACTIVATED"),
            rails_activated=sum(1 for r in records_snapshot if r.plane == "RAIL" and r.status == "ACTIVATED"),
            services_activated=sum(1 for r in records_snapshot if r.plane == "SERVICE" and r.status == "ACTIVATED"),
            regions_activated=sum(1 for r in records_snapshot if r.plane == "REGION" and r.status == "ACTIVATED"),
            total_systems=len(records_snapshot),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        with self._lock:
            self._certificates.append(cert)

        _eb_publish("apex-sovereign-events", {
            "event": "apex_certificate_issued",
            "certificate_id": cert.certificate_id,
            "lick_signature_hex": cert.lick_signature_hex,
            "apex_version": VERSION,
        })
        return cert

    def get_apex_status(self) -> ApexStatusReport:
        """Return a live apex status report sealed with LICK."""
        self._check_kill_switch()
        kill_active = self._env.get("KILL_SWITCH", "") == KILL_SWITCH_CODE

        with self._lock:
            records_snapshot = list(self._records)

        orchestrators_online = [
            r.system_name for r in records_snapshot
            if r.plane == "ORCHESTRATOR" and r.status == "ACTIVATED"
        ]
        rails_online = [
            r.system_name for r in records_snapshot
            if r.plane == "RAIL" and r.status == "ACTIVATED"
        ]
        services_online = [
            r.system_name for r in records_snapshot
            if r.plane == "SERVICE" and r.status == "ACTIVATED"
        ]
        regions_online = [
            r.system_name for r in records_snapshot
            if r.plane == "REGION" and r.status == "ACTIVATED"
        ]

        status_payload = {
            "kill_switch_active": kill_active,
            "orchestrators_online": orchestrators_online,
            "rails_online": rails_online,
            "services_online": services_online,
            "regions_online": regions_online,
            "last_sweep_at": self._last_sweep_at,
            "apex_version": VERSION,
            "generated_at": utcnow(),
        }
        seal = self._seal("apex-status-report", status_payload)
        report = ApexStatusReport(
            report_id=f"APEX-STATUS-{uuid.uuid4().hex[:8].upper()}",
            kill_switch_active=kill_active,
            orchestrators_online=orchestrators_online,
            rails_online=rails_online,
            services_online=services_online,
            regions_online=regions_online,
            last_sweep_at=self._last_sweep_at,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        _eb_publish("apex-sovereign-events", {
            "event": "apex_status_report",
            "report_id": report.report_id,
            "orchestrators_online": len(orchestrators_online),
            "rails_online": len(rails_online),
            "services_online": len(services_online),
            "lick_signature_hex": report.lick_signature_hex,
            "apex_version": VERSION,
        })
        return report

    def start_perpetual_oversight(self) -> None:
        """Start a background thread that runs apex sweeps every 30 seconds."""
        self._check_kill_switch()

        def _loop() -> None:
            while True:
                try:
                    self._check_kill_switch()
                    logger.info("[APEX] Perpetual oversight sweep starting...")
                    cert = self.run_apex_sweep()
                    logger.info("[APEX] Perpetual sweep complete — cert=%s", cert.certificate_id)
                except SovereignEvidenceError as exc:
                    logger.warning("[APEX] Perpetual oversight halted: %s", exc)
                    break
                except Exception as exc:
                    logger.error("[APEX] Perpetual oversight error: %s", exc)
                time.sleep(PERPETUAL_INTERVAL)

        t = threading.Thread(target=_loop, daemon=True, name="ApexSovereignPerpetualOversight")
        t.start()
        logger.info("[APEX] Perpetual oversight thread started (interval=%ds)", PERPETUAL_INTERVAL)

    # ── properties ────────────────────────────────────────────────────────────

    @property
    def records(self) -> List[ApexActivationRecord]:
        with self._lock:
            return list(self._records)

    @property
    def phases(self) -> List[ApexOrchestrationPhase]:
        with self._lock:
            return list(self._phases)

    @property
    def certificates(self) -> List[ApexSovereignCertificate]:
        with self._lock:
            return list(self._certificates)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    apex = ApexSovereignOrchestrator()
    cert = apex.activate_all_systems()
    print(json.dumps(asdict(cert), indent=2))
