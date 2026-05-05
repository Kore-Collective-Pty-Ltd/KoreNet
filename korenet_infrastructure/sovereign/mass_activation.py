"""
KoreNet MASS — Master Autonomous Sovereign System — v7.7.7
==========================================================
MASS arms, coordinates, and perpetually runs the five autonomous sovereign
subsystems as a single unified mass:

  1. GBCCAutonomous          — Global Banking Correspondent Connectivity
  2. KorsAutonomous          — KoreNet Operational Rail System
  3. SentinelAutonomous      — Sovereign Sentinel Guardian
  4. GBAOrchestrator         — Global Banking Automaton (31 rails)
  5. KORSWatchdogSentinel    — KORS Watchdog & 31-system monitor

All five are armed, started perpetually, and their health is broadcast
every PERPETUAL_INTERVAL seconds.

Kill-switch: MASS-KILL-OVERRIDE-OMEGA
Evidence:    deployments/sovereign_evidence/mass_activation/
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.MASSActivation")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
        _emergency_eh_publish as _eh_emergency,
    )
except ImportError as _mass_import_err:
    logger.critical(
        "FAIL-GATE [mass_activation]: event_bus_singleton import failed — "
        "MASS events will NOT be published. Error: %s",
        _mass_import_err,
    )
    import json as _json_mass
    import os as _os_mass
    _conn_mass = _os_mass.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
    _hub_mass = _os_mass.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
    if _conn_mass:
        try:
            from azure.eventhub import EventHubProducerClient as _P_ms, EventData as _D_ms  # type: ignore
            _pl_ms = _json_mass.dumps({
                "event_type": "MASS_IMPORT_FAILURE",
                "severity": "CRITICAL",
                "error": str(_mass_import_err),
                "source": "mass_activation",
            }).encode()
            with _P_ms.from_connection_string(_conn_mass, eventhub_name=_hub_mass) as _c_ms:
                _b_ms = _c_ms.create_batch()
                _b_ms.add(_D_ms(_pl_ms))
                _c_ms.send_batch(_b_ms)
        except Exception:
            pass  # Absolute last-resort EH emit — cannot log further here

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [mass_activation]: _eb_publish dropped topic=%s "
            "(event_bus_singleton unavailable)",
            topic,
        )

    def _eh_emergency(event_type: str, details: dict) -> None:  # type: ignore[misc]
        pass

VERSION = "7.7.7"
SOVEREIGN_API = "https://api.korenet.cloud"
KILL_SWITCH_CODE = "MASS-KILL-OVERRIDE-OMEGA"
PERPETUAL_INTERVAL = 45  # seconds

EVIDENCE_DIR = "deployments/sovereign_evidence/mass_activation"

MASS_SYSTEMS = [
    "GBCC_AUTONOMOUS",
    "KORS_AUTONOMOUS",
    "SENTINEL_AUTONOMOUS",
    "GBA_ORCHESTRATOR",
    "KORS_WATCHDOG_SENTINEL",
]


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _lick_sign(payload: Dict[str, Any]) -> str:
    key = None
    for var in ("UNIVERSAL_LICK_HMAC_KEY", "KORE_LICK_HMAC_KEY", "LICK_HMAC_SECRET"):
        key = os.environ.get(var)
        if key:
            break
    if not key:
        logger.critical(
            "FAIL-GATE [mass_activation._lick_sign]: no LICK HMAC key in env — "
            "routing LICK_KEY_MISSING to Event Hub."
        )
        _eh_emergency("LICK_KEY_MISSING", {
            "source": "mass_activation._lick_sign",
            "error": "no LICK HMAC key in env — check UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY",
        })
        raise RuntimeError(
            "mass_activation._lick_sign: LICK HMAC key not configured. "
            "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
        )
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()


def _http_post(url: str, payload: Dict[str, Any], timeout: int = 15) -> Dict[str, Any]:
    headers = {
        "Content-Type": "application/json",
        "X-Sovereign-Version": VERSION,
        "X-Lick-Sig": _lick_sign(payload),
        "X-Request-Id": str(uuid.uuid4()),
    }
    jwt = os.environ.get("SUPERADMIN_JWT_TOKEN", "")
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"

    try:
        import requests as _req
        r = _req.post(url, json=payload, headers=headers, timeout=timeout)
        return {"status_code": r.status_code, "ok": r.ok, "body": r.text}
    except Exception as _req_exc:
        logger.warning("_http_post requests failed for %s: %s — trying urllib", url, _req_exc)

    try:
        import urllib.request as _ur
        data = json.dumps(payload).encode()
        req = _ur.Request(url, data=data, headers=headers, method="POST")
        with _ur.urlopen(req, timeout=timeout) as r:
            return {"status_code": r.status, "ok": r.status < 400, "body": r.read().decode()}
    except Exception as exc:
        return {"status_code": 0, "ok": False, "body": str(exc)}


def _save_evidence(name: str, data: Dict[str, Any]) -> None:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{name}.json")
    try:
        with open(path, "w") as fh:
            json.dump(data, fh, indent=2)
    except Exception as exc:
        logger.warning("Evidence save failed: %s", exc)


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class SystemArmResult:
    system: str
    armed: bool
    perpetual_started: bool
    timestamp: str
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(self.system, str(self.armed), self.timestamp)


@dataclass
class MASSActivationReport:
    activation_id: str
    timestamp: str
    systems_armed: int
    systems_total: int
    results: List[SystemArmResult]
    mass_active: bool
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(
                self.activation_id, str(self.mass_active), str(self.systems_armed), self.timestamp,
            )


# ---------------------------------------------------------------------------
# MASSActivation
# ---------------------------------------------------------------------------

class MASSActivation:
    """
    Master Autonomous Sovereign System — unified sovereign automation mass.
    Arms GBCC, KORS, Sentinel, GBA, and WatchdogSentinel as one.
    """

    def __init__(self) -> None:
        self.version = VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self._perpetual_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._activation_count = 0
        self._last_report: Optional[MASSActivationReport] = None
        self._systems_armed: Dict[str, bool] = {s: False for s in MASS_SYSTEMS}
        logger.info("[MASSActivation] v%s — MASS initialised, 5 subsystems ready", VERSION)

    def activate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = True
            logger.critical("[MASSActivation] KILL SWITCH ACTIVATED — MASS halted")
            return True
        return False

    def deactivate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = False
            logger.info("[MASSActivation] Kill switch deactivated")
            return True
        return False

    def _arm_gbcc(self) -> SystemArmResult:
        ts = _utcnow()
        try:
            from korenet_infrastructure.sovereign.gbcc_autonomous import GBCCAutonomous
            gbcc = GBCCAutonomous()
            gbcc.arm()
            gbcc.start_perpetual()
            self._systems_armed["GBCC_AUTONOMOUS"] = True
            return SystemArmResult("GBCC_AUTONOMOUS", True, True, ts)
        except Exception as exc:
            logger.error("[MASS] GBCC arm error: %s", exc)
            return SystemArmResult("GBCC_AUTONOMOUS", False, False, ts)

    def _arm_kors(self) -> SystemArmResult:
        ts = _utcnow()
        try:
            from korenet_infrastructure.sovereign.kors_autonomous import KorsAutonomous
            kors = KorsAutonomous()
            kors.arm()
            kors.start_perpetual()
            self._systems_armed["KORS_AUTONOMOUS"] = True
            return SystemArmResult("KORS_AUTONOMOUS", True, True, ts)
        except Exception as exc:
            logger.error("[MASS] KORS arm error: %s", exc)
            return SystemArmResult("KORS_AUTONOMOUS", False, False, ts)

    def _arm_sentinel(self) -> SystemArmResult:
        ts = _utcnow()
        try:
            from korenet_infrastructure.sovereign.sentinel_autonomous import SentinelAutonomous
            sentinel = SentinelAutonomous()
            sentinel.arm()
            sentinel.start_perpetual()
            self._systems_armed["SENTINEL_AUTONOMOUS"] = True
            return SystemArmResult("SENTINEL_AUTONOMOUS", True, True, ts)
        except Exception as exc:
            logger.error("[MASS] Sentinel arm error: %s", exc)
            return SystemArmResult("SENTINEL_AUTONOMOUS", False, False, ts)

    def _arm_gba(self) -> SystemArmResult:
        ts = _utcnow()
        try:
            from korenet_infrastructure.sovereign.gba_orchestrator import get_gba
            gba = get_gba()
            gba.start_perpetual()
            self._systems_armed["GBA_ORCHESTRATOR"] = True
            return SystemArmResult("GBA_ORCHESTRATOR", True, True, ts)
        except Exception as exc:
            logger.error("[MASS] GBA arm error: %s", exc)
            return SystemArmResult("GBA_ORCHESTRATOR", False, False, ts)

    def _arm_watchdog(self) -> SystemArmResult:
        ts = _utcnow()
        try:
            from korenet_infrastructure.sovereign.kors_watchdog_sentinel import KORSWatchdogSentinel
            watchdog = KORSWatchdogSentinel()
            watchdog.arm()
            watchdog.start_perpetual()
            self._systems_armed["KORS_WATCHDOG_SENTINEL"] = True
            return SystemArmResult("KORS_WATCHDOG_SENTINEL", True, True, ts)
        except Exception as exc:
            logger.error("[MASS] Watchdog arm error: %s", exc)
            return SystemArmResult("KORS_WATCHDOG_SENTINEL", False, False, ts)

    def activate(self) -> MASSActivationReport:
        """Arm and launch all five MASS subsystems concurrently."""
        if self.kill_switch_active:
            raise RuntimeError("Kill switch active — MASS halted")

        activation_id = str(uuid.uuid4())
        ts = _utcnow()

        import concurrent.futures

        arm_fns = [
            self._arm_gbcc,
            self._arm_kors,
            self._arm_sentinel,
            self._arm_gba,
            self._arm_watchdog,
        ]

        results: List[SystemArmResult] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            futures = [ex.submit(fn) for fn in arm_fns]
            for f in concurrent.futures.as_completed(futures):
                try:
                    results.append(f.result())
                except Exception as exc:
                    logger.error("[MASS] Arm future error: %s", exc)
                    results.append(SystemArmResult("UNKNOWN", False, False, ts))

        armed_count = sum(1 for r in results if r.armed)
        mass_active = armed_count == len(MASS_SYSTEMS)

        # Broadcast MASS activation
        broadcast_payload = {
            "activation_id": activation_id,
            "mass_active": mass_active,
            "systems_armed": armed_count,
            "version": VERSION,
            "timestamp": ts,
        }
        _http_post(f"{SOVEREIGN_API}/v1/mass/activation", broadcast_payload)

        with self._lock:
            self._activation_count += 1

        report = MASSActivationReport(
            activation_id=activation_id,
            timestamp=ts,
            systems_armed=armed_count,
            systems_total=len(MASS_SYSTEMS),
            results=results,
            mass_active=mass_active,
        )
        self._last_report = report

        _save_evidence(f"mass_{activation_id[:8]}", {
            "activation_id": activation_id,
            "timestamp": ts,
            "systems_armed": armed_count,
            "mass_active": mass_active,
            "seal_hash": report.seal_hash,
        })

        logger.info(
            "[MASSActivation] Activation %s — %d/%d systems armed | mass_active=%s",
            activation_id[:8], armed_count, len(MASS_SYSTEMS), mass_active,
        )
        _eb_publish("control-plane-events", {
            "event_type": "MASS_ACTIVATION_COMPLETE",
            "activation_id": activation_id,
            "systems_armed": armed_count,
            "systems_total": len(MASS_SYSTEMS),
            "mass_active": mass_active,
            "severity": "INFO",
            "sovereign_version": VERSION,
        })
        return report

    def start_perpetual(self) -> None:
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            return

        def _loop() -> None:
            logger.info("[MASSActivation] Perpetual oversight loop started — interval=%ds", PERPETUAL_INTERVAL)
            while True:
                if not self.kill_switch_active:
                    try:
                        self.activate()
                    except Exception as exc:
                        logger.error("[MASSActivation] Perpetual error: %s", exc)
                time.sleep(PERPETUAL_INTERVAL)

        self._perpetual_thread = threading.Thread(
            target=_loop, name="MASSPerpetual", daemon=True,
        )
        self._perpetual_thread.start()

    def status(self) -> Dict[str, Any]:
        last = self._last_report
        return {
            "version": VERSION,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_active": self.kill_switch_active,
            "activation_count": self._activation_count,
            "systems_armed_state": dict(self._systems_armed),
            "perpetual_running": bool(self._perpetual_thread and self._perpetual_thread.is_alive()),
            "last_mass_active": last.mass_active if last else None,
            "last_timestamp": last.timestamp if last else None,
        }


# ---------------------------------------------------------------------------
# Singleton & convenience
# ---------------------------------------------------------------------------

_mass_instance: Optional[MASSActivation] = None
_singleton_lock = threading.Lock()


def get_mass() -> MASSActivation:
    global _mass_instance
    with _singleton_lock:
        if _mass_instance is None:
            _mass_instance = MASSActivation()
    return _mass_instance


def activate_mass() -> MASSActivationReport:
    """Top-level convenience: activate MASS and return report."""
    return get_mass().activate()
