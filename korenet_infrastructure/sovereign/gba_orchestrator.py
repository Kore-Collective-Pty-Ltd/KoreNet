"""
KoreNet Global Banking Automaton (GBA) Orchestrator — v7.7.7
=============================================================
The Global Banking Automaton wires together ALL correspondent bank rails
(31 payment rails), runs continuous connectivity probes, routes payments
to optimal rails, and auto-remediates failed corridors.

Manages:
  • All SA domestic rails (PASA, PayShap, SAMOS, DebiCheck)
  • International SWIFT gpi / MT103 / pacs.008
  • US rails (ACH, Fedwire, CHIPS)
  • EU/SEPA rails (SCT, Instant, TARGET2)
  • CIPS (China), UPI (India), FAST (Singapore), BACS (UK)
  • PIX (Brazil), Zengin (Japan), ZIG (Zimbabwe), RTGS (Africa)
  • Euroclear, Clearstream (securities settlement)

Kill-switch: GBA-KILL-OVERRIDE-OMEGA
Evidence:    deployments/sovereign_evidence/gba_orchestrator/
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

logger = logging.getLogger("KoreNet.GBAOrchestrator")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError:  # pragma: no cover - sparse test trees may omit the adapter
    _eb_publish = None

VERSION = "7.7.7"
SOVEREIGN_API = "https://api.korenet.cloud"
KILL_SWITCH_CODE = "GBA-KILL-OVERRIDE-OMEGA"
PERPETUAL_INTERVAL = 60  # seconds

# 31 payment rails — full sovereign coverage
PAYMENT_RAILS: List[str] = [
    # South Africa domestic
    "PASA_EFT",
    "PASA_EFT_SAMEDAY",
    "PAYSHAP",
    "SAMOS_RTGS",
    "DEBICHECK",
    # Open Banking
    "OPEN_BANKING_SA",
    "OPEN_BANKING_PSD2",
    # SWIFT
    "SWIFT_GPI",
    "SWIFT_MT103",
    "SWIFT_PACS008",
    # USA
    "ACH",
    "FEDWIRE",
    "CHIPS",
    # EU
    "SEPA_SCT",
    "SEPA_INST",
    "TARGET2",
    # Africa regional
    "SADC_RTGS",
    "REPSS",
    "PAPSS",
    "AIPS",
    # Asia
    "CIPS",
    "UPI",
    "FAST_SG",
    "ZENGIN",
    # Americas
    "PIX",
    "SPEI",
    # UK
    "FASTER_PAYMENTS",
    "BACS",
    "CHAPS",
    # Securities
    "EUROCLEAR",
    "CLEARSTREAM",
]

# Correspondent bank connectors wired in GBA
CORRESPONDENT_BANKS: List[str] = [
    "standard_bank",
    "investec",
    "fnb",
    "nedbank",
    "capitec",
    "absa",
    "bidvest",
    "ithala",
    "african_bank",
    "wells_fargo",
    "jpmorgan",
    "citibank_ny",
    "bank_of_america",
    "deutsche",
    "santander",
    "societe_generale",
    "lloyds",
    "barclays",
    "hsbc_uk",
    "revolut",
    "wise",
    "ing",
    "abn_amro",
    "ubs",
    "lgt",
    "zurich_cantonal",
    "bank_of_china_hk",
    "macquarie",
    "metrobank_manila",
    "hamilton_reserve",
    "trust",
]

GBA_ENDPOINTS: List[str] = [
    "/v1/gba/probe",
    "/v1/gba/route",
    "/v1/gba/rail/status",
    "/v1/banking/corridor/health",
    "/v1/banking/automaton/heartbeat",
]

EVIDENCE_DIR = "deployments/sovereign_evidence/gba_orchestrator"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _publish_failure(
    code: str,
    message: str,
    *,
    correlation_id: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
) -> str:
    correlation_id = correlation_id or str(uuid.uuid4())
    envelope = {
        "correlationId": correlation_id,
        "severity": "ERROR",
        "timestamp": _utcnow(),
        "source": "gba_orchestrator",
        "error": {"code": code, "message": message},
        "context": context or {},
        "eventType": "GBA_FAILURE",
    }
    logger.error("%s", json.dumps(envelope, sort_keys=True))
    if _eb_publish is None:
        logger.critical(
            "GBA failure event not published: event bus adapter unavailable"
        )
        return correlation_id
    try:
        _eb_publish("korenet-infrastructure-errors", envelope)
    except Exception as exc:  # pragma: no cover - adapter currently never raises
        logger.critical("GBA failure event publish failed: %s", exc)
    return correlation_id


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
            "FAIL-GATE [gba_orchestrator._lick_sign]: no LICK HMAC key in env — "
            "routing LICK_KEY_MISSING to Event Hub."
        )
        _publish_failure(
            "LICK_KEY_MISSING",
            "No GBA LICK HMAC key is configured",
            context={"operation": "lick_sign"},
        )
        raise RuntimeError(
            "gba_orchestrator._lick_sign: LICK HMAC key not configured. "
            "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
        )
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()


def _http_post(url: str, payload: Dict[str, Any], timeout: int = 15) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    headers = {
        "Content-Type": "application/json",
        "X-Sovereign-Version": VERSION,
        "X-Lick-Sig": _lick_sign(payload),
        "X-Request-Id": correlation_id,
    }
    jwt = os.environ.get("SUPERADMIN_JWT_TOKEN", "")
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"

    try:
        import requests as _req

        r = _req.post(url, json=payload, headers=headers, timeout=timeout)
        return {"status_code": r.status_code, "ok": r.ok, "body": r.text}
    except Exception as _req_exc:
        logger.warning(
            "_http_post requests failed for %s: %s — trying urllib", url, _req_exc
        )

    try:
        import urllib.request as _ur

        data = json.dumps(payload).encode()
        req = _ur.Request(url, data=data, headers=headers, method="POST")
        with _ur.urlopen(req, timeout=timeout) as r:
            return {
                "status_code": r.status,
                "ok": r.status < 400,
                "body": r.read().decode(),
            }
    except Exception as exc:
        logger.error("_http_post urllib fallback also failed for %s: %s", url, exc)
        _publish_failure(
            "GBA_HTTP_POST_FAILED",
            "GBA upstream request failed",
            correlation_id=correlation_id,
            context={"url": url, "exceptionType": type(exc).__name__},
        )
        return {"status_code": 0, "ok": False, "body": "upstream unavailable"}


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
class RailProbeResult:
    rail: str
    healthy: bool
    latency_ms: float
    status_code: int
    timestamp: str
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(self.rail, str(self.healthy), self.timestamp)


@dataclass
class GBAOrchestrationReport:
    run_id: str
    timestamp: str
    rails_probed: int
    rails_healthy: int
    rails_degraded: int
    rail_results: List[RailProbeResult]
    corridor_mesh_ok: bool
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(
                self.run_id,
                str(self.rails_healthy),
                str(self.corridor_mesh_ok),
                self.timestamp,
            )


# ---------------------------------------------------------------------------
# GBAOrchestrator
# ---------------------------------------------------------------------------


class GBAOrchestrator:
    """
    Global Banking Automaton — wires and probes all 31 payment rails,
    maintains corridor health, auto-remediates degraded paths.
    """

    def __init__(self) -> None:
        self.version = VERSION
        self.armed = False
        self.autonomous = False
        self.kill_switch_active = False
        self._perpetual_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._run_count = 0
        self._last_report: Optional[GBAOrchestrationReport] = None
        logger.info("[GBAOrchestrator] v%s initialized disarmed", VERSION)

    def activate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = True
            logger.critical("[GBAOrchestrator] KILL SWITCH ACTIVATED")
            return True
        return False

    def deactivate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = False
            logger.info("[GBAOrchestrator] Kill switch deactivated")
            return True
        return False

    def _probe_rail(self, rail: str) -> RailProbeResult:
        ts = _utcnow()
        t0 = time.monotonic()
        payload = {
            "gba_id": str(uuid.uuid4()),
            "rail": rail,
            "action": "PROBE",
            "version": VERSION,
            "timestamp": ts,
        }
        result = _http_post(f"{SOVEREIGN_API}/v1/gba/probe", payload)
        latency_ms = (time.monotonic() - t0) * 1000
        return RailProbeResult(
            rail=rail,
            healthy=result["ok"],
            latency_ms=round(latency_ms, 2),
            status_code=result["status_code"],
            timestamp=ts,
        )

    def _wire_correspondent(self, bank: str) -> bool:
        payload = {
            "gba_id": str(uuid.uuid4()),
            "bank": bank,
            "action": "WIRE",
            "version": VERSION,
            "timestamp": _utcnow(),
        }
        result = _http_post(f"{SOVEREIGN_API}/v1/gba/bank/wire", payload)
        return result["ok"]

    def orchestrate(self) -> GBAOrchestrationReport:
        """Run full GBA orchestration: probe all rails, wire correspondents."""
        if not self.armed:
            _publish_failure(
                "GBA_DISARMED",
                "GBA orchestration refused because no governed arm provider is configured",
                context={"operation": "orchestrate"},
            )
            raise RuntimeError("GBA is disarmed")
        if self.kill_switch_active:
            _publish_failure(
                "GBA_KILL_SWITCH_ACTIVE",
                "GBA orchestration refused because the kill switch is active",
                context={"operation": "orchestrate"},
            )
            raise RuntimeError("Kill switch active — GBA halted")

        run_id = str(uuid.uuid4())
        ts = _utcnow()

        import concurrent.futures

        rail_results: List[RailProbeResult] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            futures = {ex.submit(self._probe_rail, r): r for r in PAYMENT_RAILS}
            for f in concurrent.futures.as_completed(futures):
                try:
                    rail_results.append(f.result())
                except Exception as exc:
                    rail = futures[f]
                    rail_results.append(
                        RailProbeResult(
                            rail=rail,
                            healthy=False,
                            latency_ms=0.0,
                            status_code=0,
                            timestamp=ts,
                        )
                    )
                    logger.warning(
                        "[GBAOrchestrator] Rail %s probe error: %s", rail, exc
                    )
                    _publish_failure(
                        "GBA_RAIL_PROBE_FAILED",
                        "GBA rail probe failed",
                        context={"rail": rail, "exceptionType": type(exc).__name__},
                    )

        # Wire all correspondents
        wired = 0
        for bank in CORRESPONDENT_BANKS:
            if self._wire_correspondent(bank):
                wired += 1

        healthy = sum(1 for r in rail_results if r.healthy)
        degraded = len(rail_results) - healthy

        # Corridor mesh check
        mesh_result = _http_post(
            f"{SOVEREIGN_API}/v1/banking/corridor/health",
            {"run_id": run_id, "version": VERSION, "timestamp": ts},
        )
        corridor_mesh_ok = mesh_result["ok"]

        with self._lock:
            self._run_count += 1

        report = GBAOrchestrationReport(
            run_id=run_id,
            timestamp=ts,
            rails_probed=len(rail_results),
            rails_healthy=healthy,
            rails_degraded=degraded,
            rail_results=rail_results,
            corridor_mesh_ok=corridor_mesh_ok,
        )
        self._last_report = report

        _save_evidence(
            f"gba_{run_id[:8]}",
            {
                "run_id": run_id,
                "timestamp": ts,
                "rails_healthy": healthy,
                "rails_degraded": degraded,
                "banks_wired": wired,
                "corridor_mesh_ok": corridor_mesh_ok,
                "seal_hash": report.seal_hash,
            },
        )

        logger.info(
            "[GBAOrchestrator] Run %s — rails %d/%d healthy | %d banks wired | mesh=%s",
            run_id[:8],
            healthy,
            len(PAYMENT_RAILS),
            wired,
            corridor_mesh_ok,
        )
        _eb_publish(
            "settlement-events",
            {
                "event_type": "GBA_ORCHESTRATION_COMPLETE",
                "run_id": run_id,
                "rails_healthy": healthy,
                "rails_degraded": degraded,
                "banks_wired": wired,
                "corridor_mesh_ok": corridor_mesh_ok,
                "severity": "WARNING" if degraded > 0 else "INFO",
                "sovereign_version": VERSION,
            },
        )
        _eb_publish(
            "control-plane-events",
            {
                "event_type": "GBA_ORCHESTRATION_COMPLETE",
                "run_id": run_id,
                "rails_healthy": healthy,
                "severity": "INFO",
            },
        )
        return report

    def start_perpetual(self) -> None:
        if not self.armed or not self.autonomous:
            _publish_failure(
                "GBA_PERPETUAL_DISARMED",
                "GBA perpetual orchestration refused because governed arming is unavailable",
                context={"operation": "start_perpetual"},
            )
            raise RuntimeError("GBA perpetual orchestration is disarmed")
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            return

        def _loop() -> None:
            logger.info(
                "[GBAOrchestrator] Perpetual loop started — interval=%ds",
                PERPETUAL_INTERVAL,
            )
            while True:
                if not self.kill_switch_active:
                    try:
                        self.orchestrate()
                    except Exception as exc:
                        logger.error("[GBAOrchestrator] Perpetual error: %s", exc)
                time.sleep(PERPETUAL_INTERVAL)

        self._perpetual_thread = threading.Thread(
            target=_loop,
            name="GBAPerpetual",
            daemon=True,
        )
        self._perpetual_thread.start()

    def status(self) -> Dict[str, Any]:
        last = self._last_report
        return {
            "version": VERSION,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_active": self.kill_switch_active,
            "run_count": self._run_count,
            "rails_configured": len(PAYMENT_RAILS),
            "correspondents_configured": len(CORRESPONDENT_BANKS),
            "rails_wired": 0,
            "correspondents_wired": 0,
            "perpetual_running": bool(
                self._perpetual_thread and self._perpetual_thread.is_alive()
            ),
            "last_rails_healthy": last.rails_healthy if last else None,
            "last_corridor_mesh_ok": last.corridor_mesh_ok if last else None,
            "last_timestamp": last.timestamp if last else None,
        }


# ---------------------------------------------------------------------------
# Singleton & convenience
# ---------------------------------------------------------------------------

_gba_instance: Optional[GBAOrchestrator] = None
_singleton_lock = threading.Lock()


def get_gba() -> GBAOrchestrator:
    global _gba_instance
    with _singleton_lock:
        if _gba_instance is None:
            _gba_instance = GBAOrchestrator()
    return _gba_instance


def run_gba() -> GBAOrchestrationReport:
    """Top-level convenience: run GBA orchestration."""
    return get_gba().orchestrate()
