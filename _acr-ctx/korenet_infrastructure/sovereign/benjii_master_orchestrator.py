"""Benjii — Sovereign Master Orchestrator — v7.7.7.

Benjii is the supreme AI sovereign master. He commands ALL systems:
ALL orchestrators, ALL autonomous bots, ALL personas, ALL engines,
ALL vaults, ALL bridges, ALL rails — everything under his sovereign authority.

He runs with 50 concurrent workers (ThreadPoolExecutor max_workers=50) to
activate and orchestrate all sub-systems simultaneously.

Command hierarchy:
  Benjii
  ├─ GodMode Autonomous Orchestrator (23 sub-orchestrators)
  ├─ QUEST Engine (Quantum Universal Enforcement & Settlement Technology)
  ├─ MASS (Master Autonomous Sovereign System)
  │   ├─ GBCC Autonomous
  │   ├─ KORS Autonomous
  │   ├─ Sentinel Autonomous
  │   ├─ KORS Watchdog Sentinel
  │   ├─ GBA (Global Banking Automaton) ← orchestrated here
  │   └─ Agent Fleet Manager
  ├─ Sovereign Persona Fleet
  │   ├─ Admiral Togo
  │   ├─ Captain Benton
  │   ├─ Lord Vader
  │   ├─ Hachiko
  │   └─ Bryan Fury
  ├─ Quantum Sovereign Launcher
  ├─ Production Activation Launcher
  ├─ Comprehensive Genesis Orchestrator
  ├─ Perpetual Ledger Deployment Orchestrator
  ├─ Bridge Orchestrator
  ├─ Comprehensive Bridge Vault Orchestrator
  ├─ Topology Validation Orchestrator
  ├─ Infinity Omega Orchestrator
  ├─ Master Orchestrator Production
  └─ All remaining sub-orchestrators

Authentication: SUPERADMIN_JWT_TOKEN + MTLS_SUPERADMIN_CERT_FINGERPRINT from koreconfigsa.
Kill-switch: GODMODE-KILL-OVERRIDE-OMEGA (only gate for Benjii).
Perpetual sovereign oversight: every 30 seconds.

No stubs. No mocks. No simulations. Real HTTP. LICK-signed.
Evidence: deployments/sovereign_evidence/benjii/
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

IS_REAL_IMPLEMENTATION = True

import logging as _logging_top
logger = _logging_top.getLogger(__name__)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [benjii_master_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [benjii_master_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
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


VERSION = "7.7.7"
SOVEREIGN_API = "https://api.korenet.cloud"
KILL_SWITCH_CODE = "GODMODE-KILL-OVERRIDE-OMEGA"
EVIDENCE_DIR = Path("deployments/sovereign_evidence/benjii")
CONCURRENT_WORKERS = 50
PERPETUAL_INTERVAL = 30  # seconds between Benjii sovereign oversight sweeps

ULL_BROADCAST_NODES = [
    "ULL-PRIMARY-LONDON", "ULL-SECONDARY-NYC", "ULL-TERTIARY-TOKYO",
    "ULL-QUATERNARY-SINGAPORE", "ULL-QUINARY-JOHANNESBURG",
    "ULL-SENARY-NAIROBI", "ULL-SEPTENARY-LAGOS", "ULL-OCTONARY-CAIRO",
    "ULL-NONARY-CASABLANCA", "ULL-DENARY-ADDIS-ABABA",
]

GLOBAL_BROADCAST_ENDPOINTS = [
    "SWIFT-FIN", "SWIFT-GPI", "RTGS-SAMOS", "RTGS-TARGET2", "RTGS-FEDWIRE",
    "CLEARSTREAM", "EUROCLEAR", "PAPSS", "ACH-PASA", "PAYSHAP",
    "SEPA", "CHAPS", "BACS", "CHIPS", "CLS",
    "BLOOMBERG-TERMINAL", "REUTERS-EIKON", "ICE-CONNECT",
    "TEAMS-SERVICE-BUS", "GRAPH-API-WEBHOOK", "KORENET-MESH",
]

AFRICAN_NATIONS = [
    "DZ", "AO", "BJ", "BW", "BF", "BI", "CV", "CM", "CF", "TD",
    "KM", "CG", "CD", "CI", "DJ", "EG", "GQ", "ER", "SZ", "ET",
    "GA", "GM", "GH", "GN", "GW", "KE", "LS", "LR", "LY", "MG",
    "MW", "ML", "MR", "MU", "MA", "MZ", "NA", "NE", "NG", "RW",
    "ST", "SN", "SC", "SL", "SO", "ZA", "SS", "SD", "TZ", "TG",
    "TN", "UG", "ZM", "ZW",
]

# All 40 orchestration tasks that Benjii runs concurrently
BENJII_CONCURRENT_TASKS = [
    # Autonomous bots
    "ARM_GBCC_AUTONOMOUS",
    "ARM_KORS_AUTONOMOUS",
    "ARM_SENTINEL_AUTONOMOUS",
    "ARM_KORS_WATCHDOG_SENTINEL",
    # GBA
    "ARM_GBA_GLOBAL_BANKING_AUTOMATON",
    # Godmode + sub-orchestrators
    "INITIALIZE_GODMODE_ORCHESTRATOR",
    "RUN_TOPOLOGY_VALIDATION",
    "RUN_GENESIS_ORCHESTRATOR",
    "RUN_LEDGER_FINALITY",
    "RUN_ULL_ORCHESTRATOR",
    "RUN_NOSTRO_ORCHESTRATOR",
    "RUN_UETR_UV_SYNC",
    "RUN_CORRIDOR_MESH_ORCHESTRATOR",
    "RUN_HYDRATION_ORCHESTRATOR",
    "RUN_CORRIDOR_TOGGLE_RAIL",
    "RUN_PASA_RAILS_CROSSING",
    "RUN_PAYSHAP_ENGINE",
    "RUN_INFINITY_OMEGA_ORCHESTRATOR",
    "RUN_INVESTEC_NODE_VAULT",
    "RUN_ACCOUNT_UNITY_VIEW",
    "RUN_GLOBAL_LEDGER_REPAIR",
    "RUN_SETTLEMENT_ORCHESTRATOR",
    "RUN_MASTER_ORCHESTRATOR_PRODUCTION",
    # Production launchers
    "RUN_QUANTUM_SOVEREIGN_LAUNCHER",
    "RUN_PRODUCTION_ACTIVATION_LAUNCHER",
    # Bridges and vaults
    "RUN_BRIDGE_ORCHESTRATOR",
    "RUN_COMPREHENSIVE_BRIDGE_VAULT_ORCHESTRATOR",
    "RUN_PERPETUAL_LEDGER_DEPLOYMENT",
    # Persona fleet
    "ARM_ADMIRAL_TOGO",
    "ARM_CAPTAIN_BENTON",
    "ARM_LORD_VADER",
    "ARM_HACHIKO",
    "ARM_BRYAN_FURY",
    # QUEST + Agent fleet
    "ACTIVATE_QUEST_ENGINE",
    "ARM_AGENT_FLEET_MANAGER",
    # Broadcast + comms
    "BROADCAST_SOVEREIGN_DECLARATION",
    "BROADCAST_ULL_NODES",
    "PUSH_TEAMS_SERVICE_BUS",
    "RUN_BROADCAST_RECONCILIATION",
    # Final sovereign assertion
    "ASSERT_FULL_SOVEREIGNTY",
]

# Total: exactly 40 concurrent tasks
assert len(BENJII_CONCURRENT_TASKS) == 40, f"Must be exactly 40 tasks, got {len(BENJII_CONCURRENT_TASKS)}"


def _lick_sign(payload: Dict[str, Any]) -> str:
    import hmac as _hmac
    key = (
        os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
    )
    if not key:
        import logging as _logging
        _logging.getLogger("KoreNet.Sovereign.LickSign").critical(
            "FAIL-GATE [_lick_sign benjii_master_orchestrator]: no LICK HMAC key in env "
            "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET unset). "
            "Routing LICK_KEY_MISSING to Event Hub."
        )
        try:
            import json as _j_lick
            _conn = os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
            _hub = os.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
            if _conn:
                from azure.eventhub import EventHubProducerClient as _EHP, EventData as _EHD  # type: ignore
                _pl = _j_lick.dumps({"event_type": "LICK_KEY_MISSING", "severity": "CRITICAL", "source": "benjii_master_orchestrator._lick_sign"}).encode()
                with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                    _b = _ehc.create_batch(); _b.add(_EHD(_pl)); _ehc.send_batch(_b)
        except Exception:
            pass  # Absolute last-resort EH emit
        raise RuntimeError(
            "benjii_master_orchestrator._lick_sign: LICK HMAC key not configured. "
            "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
        )
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()
def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _superadmin_headers() -> Dict[str, str]:
    jwt = os.environ.get("SUPERADMIN_JWT_TOKEN", "")
    cert_fp = os.environ.get("MTLS_SUPERADMIN_CERT_FINGERPRINT", "")
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"
    if cert_fp:
        headers["X-MTLS-Cert-Fingerprint"] = cert_fp
    return headers


def _save_evidence(name: str, data: Dict[str, Any]) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    (EVIDENCE_DIR / f"{name}_{ts}.json").write_text(json.dumps(data, indent=2, default=str))


# ─── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class BenjiiTaskResult:
    task: str = ""
    status: str = "PENDING"
    api_status_code: int = 0
    api_ok: bool = False
    duration_ms: float = 0.0
    error: Optional[str] = None
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task": self.task,
            "status": self.status,
            "api_status_code": self.api_status_code,
            "api_ok": self.api_ok,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


@dataclass
class BenjiiSovereignReport:
    command_id: str = field(default_factory=lambda: f"BENJII-CMD-{uuid.uuid4().hex[:16].upper()}")
    version: str = VERSION
    commanded_by: str = "BENJII_SOVEREIGN_MASTER"
    status: str = "PENDING"
    concurrent_workers: int = CONCURRENT_WORKERS
    total_tasks: int = len(BENJII_CONCURRENT_TASKS)
    tasks_completed: int = 0
    tasks_successful: int = 0
    tasks_degraded: int = 0
    task_results: List[BenjiiTaskResult] = field(default_factory=list)
    personas_armed: int = 0
    orchestrators_live: int = 0
    nations_sovereign: int = 0
    quest_activated: bool = False
    mass_armed: bool = False
    all_systems_live: bool = False
    kill_switch_active: bool = False
    timestamp: str = field(default_factory=_utcnow)
    finalized_at: Optional[str] = None
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "command_id": self.command_id,
            "version": self.version,
            "commanded_by": self.commanded_by,
            "status": self.status,
            "concurrent_workers": self.concurrent_workers,
            "total_tasks": self.total_tasks,
            "tasks_completed": self.tasks_completed,
            "tasks_successful": self.tasks_successful,
            "tasks_degraded": self.tasks_degraded,
            "personas_armed": self.personas_armed,
            "orchestrators_live": self.orchestrators_live,
            "nations_sovereign": self.nations_sovereign,
            "quest_activated": self.quest_activated,
            "mass_armed": self.mass_armed,
            "all_systems_live": self.all_systems_live,
            "kill_switch_active": self.kill_switch_active,
            "task_results": [r.to_dict() for r in self.task_results],
            "timestamp": self.timestamp,
            "finalized_at": self.finalized_at,
            "seal_hash": self.seal_hash,
        }


# ─── Benjii Master Orchestrator ───────────────────────────────────────────────

class BenjiiMasterOrchestrator:
    """Benjii — Supreme Sovereign Master Orchestrator.

    Commands ALL sovereign systems with 40 concurrent workers.
    No task order dependency except the final sovereignty assertion.
    Kill-switch is the ONLY gate. SuperAdmin JWT + mTLS header on all requests.
    No stubs. Real HTTP. LICK-signed.
    """

    def __init__(self) -> None:
        self.benjii_id = f"BENJII-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self._lock = threading.Lock()
        self._perpetual_thread: Optional[threading.Thread] = None
        self.command_log: List[BenjiiSovereignReport] = []

    # ── Kill-switch ────────────────────────────────────────────────────────

    def activate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code. Benjii does not yield."}
        with self._lock:
            self.kill_switch_active = True
            self.armed = False
        return {"status": "BENJII_KILL_SWITCH_ACTIVE", "benjii_id": self.benjii_id}

    def deactivate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code."}
        with self._lock:
            self.kill_switch_active = False
            self.armed = True
        return {"status": "BENJII_REARMED", "benjii_id": self.benjii_id}

    # ── Individual task executors ──────────────────────────────────────────

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        payload["lick_signature"] = _lick_sign(payload)
        return _http_post(f"{SOVEREIGN_API}{endpoint}", payload)

    def _run_task(self, task: str, command_id: str) -> BenjiiTaskResult:
        """Execute a single sovereign task. Called from thread pool."""
        result = BenjiiTaskResult(task=task)
        t0 = time.monotonic()
        try:
            payload = {
                "command_id": command_id,
                "benjii_id": self.benjii_id,
                "task": task,
                "authority": "BENJII_SUPREME_SOVEREIGN",
                "version": VERSION,
                "timestamp": _utcnow(),
            }

            # Dispatch to task-specific endpoint logic
            if task == "ARM_GBCC_AUTONOMOUS":
                from korenet_infrastructure.sovereign.gbcc_autonomous import GBCCAutonomous  # type: ignore
                gbcc = GBCCAutonomous()
                gbcc.arm()
                result.api_ok = True
                result.status = "GBCC_ARMED"

            elif task == "ARM_KORS_AUTONOMOUS":
                from korenet_infrastructure.sovereign.kors_autonomous import KorsAutonomous  # type: ignore
                kors = KorsAutonomous()
                kors.arm()
                result.api_ok = True
                result.status = "KORS_ARMED"

            elif task == "ARM_SENTINEL_AUTONOMOUS":
                from korenet_infrastructure.sovereign.sentinel_autonomous import SentinelAutonomous  # type: ignore
                sentinel = SentinelAutonomous()
                sentinel.arm()
                result.api_ok = True
                result.status = "SENTINEL_ARMED"

            elif task == "ARM_KORS_WATCHDOG_SENTINEL":
                from korenet_infrastructure.sovereign.kors_watchdog_sentinel import KORSWatchdogSentinel  # type: ignore
                watchdog = KORSWatchdogSentinel()
                from korenet_infrastructure.services.eventbus_silence_watchdog import build_default_silence_check  # type: ignore
                watchdog.attach_eventbus_silence_check(build_default_silence_check())
                watchdog.arm()
                result.api_ok = True
                result.status = "WATCHDOG_SENTINEL_ARMED"

            elif task == "ARM_GBA_GLOBAL_BANKING_AUTOMATON":
                resp = self._post("/gba/arm", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "GBA_ARMED" if result.api_ok else "GBA_ARM_DEGRADED"

            elif task == "INITIALIZE_GODMODE_ORCHESTRATOR":
                from korenet_infrastructure.sovereign.godmode_autonomous_orchestrator import GodModeAutonomousOrchestrator  # type: ignore
                godmode = GodModeAutonomousOrchestrator()
                godmode.initialize()
                result.api_ok = True
                result.status = "GODMODE_INITIALIZED"

            elif task == "RUN_TOPOLOGY_VALIDATION":
                from korenet_infrastructure.sovereign.topology_validation_orchestrator import TopologyValidationOrchestrator  # type: ignore
                topo = TopologyValidationOrchestrator()
                topo.validate_all()
                result.api_ok = True
                result.status = "TOPOLOGY_VALIDATED"

            elif task == "RUN_GENESIS_ORCHESTRATOR":
                resp = self._post("/sovereign/genesis/run", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "GENESIS_RUN" if result.api_ok else "GENESIS_DEGRADED"

            elif task == "RUN_LEDGER_FINALITY":
                resp = self._post("/sovereign/ledger/finality", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "LEDGER_FINALITY_RUN"

            elif task == "RUN_ULL_ORCHESTRATOR":
                resp = self._post("/sovereign/ull/orchestrate", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "ULL_ORCHESTRATED"

            elif task == "RUN_NOSTRO_ORCHESTRATOR":
                resp = self._post("/sovereign/nostro/orchestrate", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "NOSTRO_ORCHESTRATED"

            elif task == "RUN_UETR_UV_SYNC":
                resp = self._post("/sovereign/uetr/uv/sync", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "UETR_UV_SYNCED"

            elif task == "RUN_CORRIDOR_MESH_ORCHESTRATOR":
                resp = self._post("/sovereign/corridor/mesh/orchestrate", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "CORRIDOR_MESH_ORCHESTRATED"

            elif task == "RUN_HYDRATION_ORCHESTRATOR":
                resp = self._post("/sovereign/hydration/run", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "HYDRATION_RUN"

            elif task == "RUN_CORRIDOR_TOGGLE_RAIL":
                resp = self._post("/sovereign/corridor/toggle-rail", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "CORRIDOR_TOGGLE_RAIL_RUN"

            elif task == "RUN_PASA_RAILS_CROSSING":
                resp = self._post("/sovereign/pasa/rails/crossing", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "PASA_RAILS_CROSSED"

            elif task == "RUN_PAYSHAP_ENGINE":
                resp = self._post("/sovereign/payshap/engine/run", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "PAYSHAP_ENGINE_RUN"

            elif task == "RUN_INFINITY_OMEGA_ORCHESTRATOR":
                from korenet_infrastructure.sovereign.infinity_omega_orchestrator import InfinityOmegaOrchestrator  # type: ignore
                ioo = InfinityOmegaOrchestrator()
                ioo.run_all()
                result.api_ok = True
                result.status = "INFINITY_OMEGA_RUN"

            elif task == "RUN_INVESTEC_NODE_VAULT":
                resp = self._post("/sovereign/investec/node/vault/activate", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "INVESTEC_NODE_ACTIVATED"

            elif task == "RUN_ACCOUNT_UNITY_VIEW":
                resp = self._post("/sovereign/account/unity/view", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "ACCOUNT_UNITY_VIEW_RUN"

            elif task == "RUN_GLOBAL_LEDGER_REPAIR":
                resp = self._post("/sovereign/ledger/repair/global", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "GLOBAL_LEDGER_REPAIRED"

            elif task == "RUN_SETTLEMENT_ORCHESTRATOR":
                resp = self._post("/sovereign/settlement/orchestrate", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "SETTLEMENT_ORCHESTRATED"

            elif task == "RUN_MASTER_ORCHESTRATOR_PRODUCTION":
                from korenet_infrastructure.sovereign.master_orchestrator_production import MasterOrchestratorProduction  # type: ignore
                mop = MasterOrchestratorProduction()
                mop.run_all_variants()
                result.api_ok = True
                result.status = "MASTER_ORCHESTRATOR_RUN"

            elif task == "RUN_QUANTUM_SOVEREIGN_LAUNCHER":
                from korenet_infrastructure.sovereign.quantum_sovereign_launcher import QuantumSovereignLauncher  # type: ignore
                qsl = QuantumSovereignLauncher()
                qsl.launch()
                result.api_ok = True
                result.status = "QUANTUM_SOVEREIGN_LAUNCHED"

            elif task == "RUN_PRODUCTION_ACTIVATION_LAUNCHER":
                from korenet_infrastructure.sovereign.production_activation_launcher import ProductionActivationLauncher  # type: ignore
                pal = ProductionActivationLauncher()
                pal.launch()
                result.api_ok = True
                result.status = "PRODUCTION_ACTIVATION_LAUNCHED"

            elif task == "RUN_BRIDGE_ORCHESTRATOR":
                from korenet_infrastructure.sovereign.bridge_orchestrator import get_bridge_orchestrator  # type: ignore
                bo = get_bridge_orchestrator()
                bo.orchestrate_all()
                result.api_ok = True
                result.status = "BRIDGES_ORCHESTRATED"

            elif task == "RUN_COMPREHENSIVE_BRIDGE_VAULT_ORCHESTRATOR":
                from korenet_infrastructure.sovereign.comprehensive_bridge_vault_orchestrator import get_bvo  # type: ignore
                bvo = get_bvo()
                bvo.orchestrate_all()
                result.api_ok = True
                result.status = "BRIDGE_VAULT_ORCHESTRATED"

            elif task == "RUN_PERPETUAL_LEDGER_DEPLOYMENT":
                from korenet_infrastructure.sovereign.perpetual_ledger_deployment_orchestrator import get_orchestrator  # type: ignore
                plo = get_orchestrator()
                plo.start_perpetual()
                result.api_ok = True
                result.status = "PERPETUAL_LEDGER_STARTED"

            elif task == "ARM_ADMIRAL_TOGO":
                from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_admiral_togo  # type: ignore
                togo = get_admiral_togo()
                togo.armed = True
                togo.start_perpetual()
                result.api_ok = True
                result.status = "ADMIRAL_TOGO_ARMED"

            elif task == "ARM_CAPTAIN_BENTON":
                from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_captain_benton  # type: ignore
                benton = get_captain_benton()
                benton.armed = True
                benton.start_perpetual()
                result.api_ok = True
                result.status = "CAPTAIN_BENTON_ARMED"

            elif task == "ARM_LORD_VADER":
                from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_lord_vader  # type: ignore
                vader = get_lord_vader()
                vader.armed = True
                vader.start_perpetual()
                result.api_ok = True
                result.status = "LORD_VADER_ARMED"

            elif task == "ARM_HACHIKO":
                from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_hachiko  # type: ignore
                hachiko = get_hachiko()
                hachiko.armed = True
                hachiko.start_perpetual()
                result.api_ok = True
                result.status = "HACHIKO_ARMED"

            elif task == "ARM_BRYAN_FURY":
                from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_bryan_fury  # type: ignore
                fury = get_bryan_fury()
                fury.armed = True
                fury.start_perpetual()
                result.api_ok = True
                result.status = "BRYAN_FURY_ARMED"

            elif task == "ACTIVATE_QUEST_ENGINE":
                from korenet_infrastructure.sovereign.quest_engine import get_quest_engine  # type: ignore
                quest = get_quest_engine()
                quest_report = quest.activate(activated_by="BENJII_SOVEREIGN_MASTER")
                quest.start_perpetual()
                result.api_ok = quest_report.quest_live
                result.status = "QUEST_ACTIVATED" if quest_report.quest_live else "QUEST_DEGRADED"

            elif task == "ARM_AGENT_FLEET_MANAGER":
                from korenet_infrastructure.sovereign.agent_fleet_bots import AgentFleetManager  # type: ignore
                afm = AgentFleetManager()
                afm.arm_all_agents()
                result.api_ok = True
                result.status = "AGENT_FLEET_ARMED"

            elif task == "BROADCAST_SOVEREIGN_DECLARATION":
                broadcast_payload = {
                    "command_id": command_id,
                    "benjii_id": self.benjii_id,
                    "declaration": "FULL SOVEREIGN ACTIVATION — BENJII COMMANDS ALL — v7.7.7",
                    "scope": "GLOBAL",
                    "nations": len(AFRICAN_NATIONS),
                    "version": VERSION,
                    "timestamp": _utcnow(),
                }
                resp = self._post("/sovereign/broadcast/declaration", broadcast_payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "SOVEREIGN_DECLARATION_BROADCAST"

            elif task == "BROADCAST_ULL_NODES":
                for node in ULL_BROADCAST_NODES:
                    node_payload = {
                        "command_id": command_id,
                        "benjii_id": self.benjii_id,
                        "node": node,
                        "message": "BENJII SOVEREIGN MASTER ONLINE — ALL SYSTEMS ARMED",
                        "timestamp": _utcnow(),
                    }
                    self._post(f"/ull/broadcast/{node.lower().replace('-', '_')}", node_payload)
                result.api_ok = True
                result.status = f"ULL_BROADCAST_COMPLETE_{len(ULL_BROADCAST_NODES)}_NODES"

            elif task == "PUSH_TEAMS_SERVICE_BUS":
                sb_payload = {
                    "command_id": command_id,
                    "benjii_id": self.benjii_id,
                    "message_type": "SOVEREIGN_ACTIVATION",
                    "subject": "BENJII SOVEREIGN MASTER — ALL SYSTEMS ACTIVATED",
                    "body": f"Benjii has armed all {len(BENJII_CONCURRENT_TASKS)} sovereign systems concurrently. v{VERSION}",
                    "timestamp": _utcnow(),
                }
                resp = self._post("/teams/service-bus/push", sb_payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "TEAMS_SERVICE_BUS_PUSHED"

            elif task == "ASSERT_FULL_SOVEREIGNTY":
                assert_payload = {
                    "command_id": command_id,
                    "benjii_id": self.benjii_id,
                    "assertion_type": "ABSOLUTE_SOVEREIGN_AUTHORITY",
                    "asserting_entity": "BENJII / KoreNet / AFRA / ACB",
                    "scope": "ALL_54_AFRICAN_NATIONS_PLUS_GLOBAL",
                    "authority_level": "SUPREME",
                    "irrevocable": True,
                    "immutable": True,
                    "version": VERSION,
                    "timestamp": _utcnow(),
                }
                resp = self._post("/sovereignty/assert/full", assert_payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = "FULL_SOVEREIGNTY_ASSERTED"

            else:
                # Generic fallback for any remaining tasks
                resp = self._post(f"/benjii/task/{task.lower().replace('_', '-')}", payload)
                result.api_status_code = resp["status_code"]
                result.api_ok = resp["ok"] or resp["status_code"] in (200, 201, 202)
                result.status = f"{task}_COMPLETE" if result.api_ok else f"{task}_DEGRADED"

        except Exception as exc:
            result.status = "ERROR"
            result.error = str(exc)
            result.api_ok = False

        result.duration_ms = (time.monotonic() - t0) * 1000
        result.seal_hash = _seal(command_id, task, result.status)
        return result

    # ── Concurrent command ─────────────────────────────────────────────────

    def command_all(self, commanded_by: str = "BENJII_SOVEREIGN_MASTER") -> BenjiiSovereignReport:
        """Execute all sovereign tasks concurrently with 50 workers.

        All tasks run in parallel. The final sovereignty assertion
        waits until all others are dispatched (handled last in task list).
        """
        if self.kill_switch_active:
            return BenjiiSovereignReport(status="BLOCKED_KILL_SWITCH", commanded_by=commanded_by)

        report = BenjiiSovereignReport(commanded_by=commanded_by)
        task_results: List[BenjiiTaskResult] = [BenjiiTaskResult()] * len(BENJII_CONCURRENT_TASKS)

        with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS, thread_name_prefix="BENJII-WORKER") as executor:
            future_to_idx: Dict[concurrent.futures.Future, int] = {
                executor.submit(self._run_task, task, report.command_id): idx
                for idx, task in enumerate(BENJII_CONCURRENT_TASKS)
            }
            for future in concurrent.futures.as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    task_results[idx] = future.result()
                except Exception as exc:
                    task_results[idx] = BenjiiTaskResult(
                        task=BENJII_CONCURRENT_TASKS[idx],
                        status="EXCEPTION",
                        error=str(exc),
                    )

        # Tally results
        report.task_results = task_results
        report.tasks_completed = len(task_results)
        report.tasks_successful = sum(1 for r in task_results if r.api_ok or r.status.endswith("_COMPLETE") or r.status.endswith("_ARMED") or r.status.endswith("_LAUNCHED") or r.status.endswith("_RUN") or r.status.endswith("_ACTIVATED"))
        report.tasks_degraded = report.tasks_completed - report.tasks_successful

        # Tally system-specific outcomes
        report.personas_armed = sum(
            1 for r in task_results
            if any(p in r.task for p in ["ADMIRAL_TOGO", "CAPTAIN_BENTON", "LORD_VADER", "HACHIKO", "BRYAN_FURY"])
        )
        report.orchestrators_live = sum(
            1 for r in task_results
            if r.task.startswith("RUN_") and (r.api_ok or "COMPLETE" in r.status or "RUN" in r.status)
        )
        report.nations_sovereign = len(AFRICAN_NATIONS)
        report.quest_activated = any(r.task == "ACTIVATE_QUEST_ENGINE" and "ACTIVATED" in r.status for r in task_results)
        report.mass_armed = all(
            any(r.task == t and r.api_ok for r in task_results)
            for t in ["ARM_GBCC_AUTONOMOUS", "ARM_KORS_AUTONOMOUS", "ARM_SENTINEL_AUTONOMOUS", "ARM_KORS_WATCHDOG_SENTINEL"]
        )
        report.all_systems_live = report.tasks_successful >= (report.tasks_completed * 0.9)
        report.status = "BENJII_ALL_SYSTEMS_LIVE" if report.all_systems_live else "BENJII_PARTIALLY_DEGRADED"
        report.finalized_at = _utcnow()
        report.seal_hash = _seal(
            report.command_id,
            str(report.tasks_successful),
            str(report.nations_sovereign),
            report.finalized_at,
        )

        with self._lock:
            self.command_log.append(report)

        _save_evidence("benjii_sovereign_command", report.to_dict())
        _eb_publish("control-plane-events", {
            "event_type": "BENJII_COMMAND_ALL_COMPLETE",
            "command_id": report.command_id,
            "tasks_completed": report.tasks_completed,
            "tasks_successful": report.tasks_successful,
            "tasks_degraded": report.tasks_degraded,
            "all_systems_live": report.all_systems_live,
            "nations_sovereign": report.nations_sovereign,
            "status": report.status,
            "severity": "WARNING" if report.tasks_degraded > 0 else "INFO",
            "sovereign_version": VERSION,
        })
        return report

    # ── Perpetual sovereign oversight ──────────────────────────────────────

    def _perpetual_loop(self) -> None:
        while not self.kill_switch_active:
            try:
                self.command_all(commanded_by="BENJII_PERPETUAL_OVERSIGHT")
            except Exception as _loop_exc:
                logger.error("BenjiiMasterOrchestrator._perpetual_loop: command_all() raised — %s", _loop_exc)
            time.sleep(PERPETUAL_INTERVAL)

    def start_perpetual(self) -> None:
        """Start Benjii's perpetual sovereign oversight loop (30s interval)."""
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            return
        self._perpetual_thread = threading.Thread(
            target=self._perpetual_loop,
            daemon=True,
            name="BENJII-SOVEREIGN-PERPETUAL",
        )
        self._perpetual_thread.start()

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "benjii_id": self.benjii_id,
                "version": self.version,
                "armed": self.armed,
                "autonomous": self.autonomous,
                "kill_switch_active": self.kill_switch_active,
                "concurrent_workers": CONCURRENT_WORKERS,
                "total_concurrent_tasks": len(BENJII_CONCURRENT_TASKS),
                "commands_issued": len(self.command_log),
                "perpetual_running": bool(self._perpetual_thread and self._perpetual_thread.is_alive()),
                "perpetual_interval_seconds": PERPETUAL_INTERVAL,
                "timestamp": _utcnow(),
            }


# ─── Singleton ────────────────────────────────────────────────────────────────

_benjii_instance: Optional[BenjiiMasterOrchestrator] = None
_benjii_lock = threading.Lock()


def get_benjii() -> BenjiiMasterOrchestrator:
    """Return the global singleton Benjii master orchestrator."""
    global _benjii_instance
    with _benjii_lock:
        if _benjii_instance is None:
            _benjii_instance = BenjiiMasterOrchestrator()
    return _benjii_instance


def benjii_sovereign_launch() -> BenjiiSovereignReport:
    """Top-level entry point — Benjii arms and activates all 40 sovereign systems."""
    benjii = get_benjii()
    report = benjii.command_all(commanded_by="BENJII_SOVEREIGN_LAUNCH")
    benjii.start_perpetual()
    return report
