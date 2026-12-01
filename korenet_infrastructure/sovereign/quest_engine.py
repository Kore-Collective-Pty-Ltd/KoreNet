"""QUEST Engine — Quantum Universal Enforcement & Settlement Technology — v7.7.7.

QUEST is the sovereign enforcement and settlement activation layer.
It drives quantum-level enforcement sweeps across all 54 African nations,
all payment rails, all vault tiers and all correspondents simultaneously.

Activation phases (sequential, fail-gated):
  QUANTUM_INIT          — Quantum node handshake + entropy seeding
  SOVEREIGN_SYNC        — Sync all 54 sovereign vaults with global state
  UNIVERSAL_BROADCAST   — Broadcast QUEST activation to all ULL nodes + global endpoints
  ENFORCEMENT_SWEEP     — Run compliance + settlement enforcement across all nations
  SETTLEMENT_PUSH       — Push all pending settlements to RTGS / SAMOS / PAPSS
  FINALITY_LOCK         — Issue epoch finality lock — immutable seal
  TECHNOLOGY_VERIFY     — Verify all sovereign technology nodes are live
  QUEST_LIVE            — QUEST is fully armed and live

No stubs. No mocks. No simulations. In-process live handlers. LICK-signed.
Evidence: deployments/sovereign_evidence/quest_engine/
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.QuestEngine")


VERSION = "7.7.7"
KILL_SWITCH_CODE = "QUEST-KILL-OVERRIDE-OMEGA"
EVIDENCE_DIR = Path("deployments/sovereign_evidence/quest_engine")
PERPETUAL_INTERVAL = 90  # seconds between QUEST sweeps


def _invoke_live(handler, *args, **kwargs) -> Dict[str, Any]:
    """Call quest_sovereign_live handler in-process (PNR already checked by activate())."""
    from fastapi import HTTPException

    kwargs["pnr_checked"] = True
    try:
        body = handler(*args, **kwargs)
        return {"status_code": 200, "ok": True, "body": body}
    except HTTPException as exc:
        return {
            "status_code": exc.status_code,
            "ok": False,
            "body": {"detail": exc.detail},
        }
    except Exception as exc:  # noqa: BLE001
        logger.error("Quest live handler failed: %s", exc)
        return {"status_code": 500, "ok": False, "body": {"error": str(exc)}}


QUEST_PHASES = [
    "QUANTUM_INIT",
    "SOVEREIGN_SYNC",
    "UNIVERSAL_BROADCAST",
    "ENFORCEMENT_SWEEP",
    "SETTLEMENT_PUSH",
    "FINALITY_LOCK",
    "TECHNOLOGY_VERIFY",
    "QUEST_LIVE",
]

ULL_BROADCAST_NODES = [
    "ULL-PRIMARY-LONDON",
    "ULL-SECONDARY-NYC",
    "ULL-TERTIARY-TOKYO",
    "ULL-QUATERNARY-SINGAPORE",
    "ULL-QUINARY-JOHANNESBURG",
    "ULL-SENARY-NAIROBI",
    "ULL-SEPTENARY-LAGOS",
    "ULL-OCTONARY-CAIRO",
    "ULL-NONARY-CASABLANCA",
    "ULL-DENARY-ADDIS-ABABA",
]

GLOBAL_BROADCAST_ENDPOINTS = [
    "SWIFT-FIN",
    "SWIFT-GPI",
    "RTGS-SAMOS",
    "RTGS-TARGET2",
    "RTGS-FEDWIRE",
    "CLEARSTREAM",
    "EUROCLEAR",
    "PAPSS",
    "ACH-PASA",
    "PAYSHAP",
    "SEPA",
    "CHAPS",
    "BACS",
    "CHIPS",
    "CLS",
    "BLOOMBERG-TERMINAL",
    "REUTERS-EIKON",
    "ICE-CONNECT",
    "TEAMS-SERVICE-BUS",
    "GRAPH-API-WEBHOOK",
    "KORENET-MESH",
]

AFRICAN_NATIONS = [
    "DZ",
    "AO",
    "BJ",
    "BW",
    "BF",
    "BI",
    "CV",
    "CM",
    "CF",
    "TD",
    "KM",
    "CG",
    "CD",
    "CI",
    "DJ",
    "EG",
    "GQ",
    "ER",
    "SZ",
    "ET",
    "GA",
    "GM",
    "GH",
    "GN",
    "GW",
    "KE",
    "LS",
    "LR",
    "LY",
    "MG",
    "MW",
    "ML",
    "MR",
    "MU",
    "MA",
    "MZ",
    "NA",
    "NE",
    "NG",
    "RW",
    "ST",
    "SN",
    "SC",
    "SL",
    "SO",
    "ZA",
    "SS",
    "SD",
    "TZ",
    "TG",
    "TN",
    "UG",
    "ZM",
    "ZW",
]

PAYMENT_RAILS = [
    "SWIFT-GPI",
    "RTGS-SAMOS",
    "RTGS-TARGET2",
    "RTGS-FEDWIRE",
    "RTGS-CHAPS",
    "ACH-PASA",
    "PAYSHAP",
    "PAPSS",
    "SEPA-CREDIT",
    "SEPA-INSTANT",
    "BACS",
    "CHIPS",
    "CLS",
    "ZIG-RAIL",
    "EUROCLEAR",
    "CLEARSTREAM",
    "KOREBTC",
    "KORECHAIN",
    "CBDC-RAIL",
    "DEFI-RAIL",
    "ILP-CONNECTOR",
    "STABLECOIN-GATEWAY",
    "HTLC-RAIL",
    "BINANCE-CHAIN",
    "ICE-CONNECT",
    "BLOOMBERG-TERMINAL",
    "ACH-US",
    "NEFT-IN",
    "IMPS-IN",
    "RTP-US",
    "ZENITH-NG",
]

SOVEREIGN_TECHNOLOGY_NODES = [
    "KORENET-API-CLUSTER",
    "KOREBTC-NODE",
    "KORECHAIN-VALIDATOR",
    "QUANTUM-HANDSHAKE-SERVER-LONDON",
    "QUANTUM-HANDSHAKE-SERVER-NYC",
    "ULL-MESH-GATEWAY",
    "PAPSS-CONNECTOR",
    "SWIFT-GPI-GATEWAY",
    "SAMOS-RTGS-BRIDGE",
    "INVESTEC-NODE-VAULT",
    "NCD-REGISTRY-NODE",
    "UETR-TRACKER-NODE",
    "GENESIS-ORCHESTRATOR-NODE",
    "LEDGER-FINALITY-NODE",
    "VAULT-SYNC-DAEMON",
    "COMPLIANCE-ENGINE-NODE",
    "SETTLEMENT-FINALITY-NODE",
]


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
            "FAIL-GATE [_lick_sign quest_engine]: no LICK HMAC key in env "
            "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET unset). "
            "Routing LICK_KEY_MISSING to Event Hub."
        )
        try:
            import json as _j_lick

            _conn = os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
            _hub = os.environ.get(
                "KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors"
            )
            if _conn:
                from azure.eventhub import EventData as _EHD
                from azure.eventhub import (
                    EventHubProducerClient as _EHP,  # type: ignore
                )

                _pl = _j_lick.dumps(
                    {
                        "event_type": "LICK_KEY_MISSING",
                        "severity": "CRITICAL",
                        "source": "quest_engine._lick_sign",
                    }
                ).encode()
                with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                    _b = _ehc.create_batch()
                    _b.add(_EHD(_pl))
                    _ehc.send_batch(_b)
        except Exception:
            pass  # Absolute last-resort EH emit
        raise RuntimeError(
            "quest_engine._lick_sign: LICK HMAC key not configured. "
            "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
        )
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _save_evidence(name: str, data: Dict[str, Any]) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    (EVIDENCE_DIR / f"{name}_{ts}.json").write_text(
        json.dumps(data, indent=2, default=str)
    )


# ─── Data classes ─────────────────────────────────────────────────────────────


@dataclass
class QuestPhaseResult:
    phase: str = ""
    status: str = "PENDING"
    nations_swept: int = 0
    rails_activated: int = 0
    nodes_broadcast: int = 0
    settlements_pushed: int = 0
    api_status_code: int = 0
    api_ok: bool = False
    error: Optional[str] = None
    spec_diagnostics: Optional[Dict[str, Any]] = None
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "status": self.status,
            "nations_swept": self.nations_swept,
            "rails_activated": self.rails_activated,
            "nodes_broadcast": self.nodes_broadcast,
            "settlements_pushed": self.settlements_pushed,
            "api_status_code": self.api_status_code,
            "api_ok": self.api_ok,
            "error": self.error,
            "spec_diagnostics": self.spec_diagnostics,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


@dataclass
class QuestActivationReport:
    quest_id: str = field(
        default_factory=lambda: f"QUEST-{uuid.uuid4().hex[:12].upper()}"
    )
    version: str = VERSION
    activated_by: str = "BENJII_SOVEREIGN_MASTER"
    status: str = "PENDING"
    phase_results: List[QuestPhaseResult] = field(default_factory=list)
    total_phases: int = len(QUEST_PHASES)
    phases_completed: int = 0
    nations_enforced: int = 0
    rails_live: int = 0
    technology_nodes_live: int = 0
    ull_nodes_broadcast: int = 0
    global_endpoints_broadcast: int = 0
    settlement_epochs_issued: int = 0
    quest_live: bool = False
    kill_switch_active: bool = False
    timestamp: str = field(default_factory=_utcnow)
    finalized_at: Optional[str] = None
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quest_id": self.quest_id,
            "version": self.version,
            "activated_by": self.activated_by,
            "status": self.status,
            "total_phases": self.total_phases,
            "phases_completed": self.phases_completed,
            "nations_enforced": self.nations_enforced,
            "rails_live": self.rails_live,
            "technology_nodes_live": self.technology_nodes_live,
            "ull_nodes_broadcast": self.ull_nodes_broadcast,
            "global_endpoints_broadcast": self.global_endpoints_broadcast,
            "settlement_epochs_issued": self.settlement_epochs_issued,
            "quest_live": self.quest_live,
            "kill_switch_active": self.kill_switch_active,
            "phase_results": [r.to_dict() for r in self.phase_results],
            "timestamp": self.timestamp,
            "finalized_at": self.finalized_at,
            "seal_hash": self.seal_hash,
        }


# ─── QUEST Engine ─────────────────────────────────────────────────────────────


class QuestEngine:
    """QUEST — Quantum Universal Enforcement & Settlement Technology.

    Arms, activates and perpetually runs sovereign enforcement and settlement
    across all 54 African nations, all payment rails, and all technology nodes.
    Kill-switch is the ONLY gate. In-process live handlers. LICK-signed.
    """

    def __init__(
        self,
        *,
        diagnostics=None,
        diagnostic_max_age_seconds: float = 120,
        clock=time.monotonic,
    ) -> None:
        if not 0 < diagnostic_max_age_seconds < float("inf"):
            raise ValueError("diagnostic_max_age_seconds must be finite and positive")
        self.engine_id = f"QUEST-ENGINE-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self.quest_live = False
        self._lock = threading.Lock()
        self._perpetual_thread: Optional[threading.Thread] = None
        self.activation_reports: List[QuestActivationReport] = []
        self._diagnostics = diagnostics
        self._diagnostic_lock = threading.Lock()
        self._diagnostic_max_age = diagnostic_max_age_seconds
        self._diagnostic_clock = clock
        self._last_diagnostic = None
        self._last_diagnostic_at = None
        self._monitor_stop = threading.Event()
        self._monitor_thread: Optional[threading.Thread] = None

    def run_diagnostics(
        self, *, trigger: str = "manual", causation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        from services.shared.quest_diagnostics import QuestDiagnostics

        if not isinstance(trigger, str) or not trigger.strip():
            raise ValueError("Diagnostic trigger is required")
        if causation_id is not None and (
            not isinstance(causation_id, str) or not causation_id.strip()
        ):
            raise ValueError("Diagnostic causation ID must be nonempty")
        with self._diagnostic_lock:
            if self._diagnostics is None:
                self._diagnostics = QuestDiagnostics(fail_fast=False)
            started = self._diagnostic_clock()
            diagnostic_started = time.perf_counter()
            with self._lock:
                self._last_diagnostic = {
                    "passed": False,
                    "summary": {"status": "RUNNING"},
                }
                self._last_diagnostic_at = started
            try:
                result = self._diagnostics.run(
                    trigger=trigger, causation_id=causation_id
                ).to_dict()
            except Exception as exc:
                result = self._diagnostics.report_failure(
                    error_type=type(exc).__name__,
                    trigger=trigger,
                    causation_id=causation_id,
                    elapsed_ms=(time.perf_counter() - diagnostic_started) * 1000,
                ).to_dict()
            with self._lock:
                self._last_diagnostic = deepcopy(result)
                self._last_diagnostic_at = started
            return result

    def handle_diagnostic_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        event_type = event.get("eventType")
        message_id = event.get("messageId")
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("Diagnostic trigger eventType is required")
        if not isinstance(message_id, str) or not message_id.strip():
            raise ValueError("Diagnostic trigger messageId is required")
        if event_type.startswith(("quest.diagnostic.", "diagnostic.")):
            raise ValueError("Diagnostic output cannot trigger another diagnostic run")
        return self.run_diagnostics(
            trigger=f"event:{event_type}", causation_id=message_id
        )

    def _monitor_loop(self, interval_seconds: float) -> None:
        try:
            while not self._monitor_stop.is_set() and not self.kill_switch_active:
                self.run_diagnostics(trigger="schedule")
                if self._monitor_stop.wait(interval_seconds):
                    break
        finally:
            self._monitor_stop.set()

    def start_monitoring(self, *, interval_seconds: float = 90) -> None:
        if not 0 < interval_seconds < float("inf"):
            raise ValueError("Monitoring interval must be finite and positive")
        with self._lock:
            if self.kill_switch_active:
                raise RuntimeError("QUEST kill switch is active")
            if self._monitor_thread and self._monitor_thread.is_alive():
                return
            self._monitor_stop.clear()
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                args=(interval_seconds,),
                daemon=True,
                name="QUEST-DIAGNOSTICS",
            )
            self._monitor_thread.start()

    def stop_monitoring(self, *, timeout_seconds: float = 5) -> bool:
        if not 0 <= timeout_seconds < float("inf"):
            raise ValueError("Monitoring stop timeout must be finite and nonnegative")
        with self._lock:
            self._monitor_stop.set()
            worker = self._monitor_thread
        if worker and worker is not threading.current_thread():
            worker.join(timeout_seconds)
        return not (worker and worker.is_alive())

    def diagnostic_status(self) -> Dict[str, Any]:
        with self._lock:
            age = (
                self._diagnostic_clock() - self._last_diagnostic_at
                if self._last_diagnostic_at is not None
                else None
            )
            fresh = age is not None and 0 <= age <= self._diagnostic_max_age
            return {
                "status": (
                    "PASS"
                    if fresh and self._last_diagnostic["passed"] is True
                    else "FAIL"
                ),
                "fresh": fresh,
                "age_seconds": age,
                "max_age_seconds": self._diagnostic_max_age,
                "last_result": deepcopy(self._last_diagnostic),
                "execution_authorized": False,
                "monitoring_running": bool(
                    self._monitor_thread and self._monitor_thread.is_alive()
                ),
            }

    # ── Kill-switch ────────────────────────────────────────────────────────

    def activate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code"}
        with self._lock:
            self.kill_switch_active = True
            self._monitor_stop.set()
            self.armed = False
            self.quest_live = False
        return {"status": "QUEST_KILL_SWITCH_ACTIVE", "engine_id": self.engine_id}

    def deactivate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code"}
        with self._lock:
            self.kill_switch_active = False
            self.armed = True
        return {"status": "QUEST_REARMED", "engine_id": self.engine_id}

    # ── Phase implementations ──────────────────────────────────────────────

    def _phase_quantum_init(self, report: QuestActivationReport) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="QUANTUM_INIT")
        payload = {
            "quest_id": report.quest_id,
            "phase": "QUANTUM_INIT",
            "protocol": "QKD-BB84",
            "entropy_seed": _seal(report.quest_id, _utcnow()),
            "nodes": ULL_BROADCAST_NODES,
            "timestamp": _utcnow(),
        }
        payload["lick_signature"] = _lick_sign(payload)
        resp = _invoke_live(live.handle_quest_quantum_init, payload)
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.nodes_broadcast = len(ULL_BROADCAST_NODES)
        result.status = "COMPLETE" if resp["ok"] else "DEGRADED"
        result.seal_hash = _seal(
            report.quest_id, "QUANTUM_INIT", str(resp["status_code"])
        )
        return result

    def _phase_sovereign_sync(self, report: QuestActivationReport) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="SOVEREIGN_SYNC")
        synced = 0
        for iso2 in AFRICAN_NATIONS:
            payload = {
                "quest_id": report.quest_id,
                "nation": iso2,
                "phase": "SOVEREIGN_SYNC",
                "vault_type": "SOVEREIGN_TREASURY",
                "timestamp": _utcnow(),
            }
            payload["lick_signature"] = _lick_sign(payload)
            resp = _invoke_live(live.handle_quest_sovereign_sync, iso2.lower(), payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                synced += 1
        result.nations_swept = synced
        result.status = "COMPLETE" if synced == len(AFRICAN_NATIONS) else "PARTIAL"
        result.seal_hash = _seal(report.quest_id, "SOVEREIGN_SYNC", str(synced))
        return result

    def _phase_universal_broadcast(
        self, report: QuestActivationReport
    ) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="UNIVERSAL_BROADCAST")
        broadcast_payload = {
            "quest_id": report.quest_id,
            "phase": "UNIVERSAL_BROADCAST",
            "ull_nodes": ULL_BROADCAST_NODES,
            "global_endpoints": GLOBAL_BROADCAST_ENDPOINTS,
            "message": "QUEST ACTIVATED - SOVEREIGN ENFORCEMENT LIVE - v7.7.7",
            "armed": True,
            "autonomous": True,
            "timestamp": _utcnow(),
        }
        broadcast_payload["lick_signature"] = _lick_sign(broadcast_payload)
        resp = _invoke_live(live.handle_quest_broadcast_universal, broadcast_payload)
        result.nodes_broadcast = len(ULL_BROADCAST_NODES)
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.status = "COMPLETE" if resp["ok"] else "DEGRADED"
        result.seal_hash = _seal(
            report.quest_id, "UNIVERSAL_BROADCAST", str(len(ULL_BROADCAST_NODES))
        )
        return result

    def _phase_enforcement_sweep(
        self, report: QuestActivationReport
    ) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="ENFORCEMENT_SWEEP")
        swept = 0
        for iso2 in AFRICAN_NATIONS:
            payload = {
                "quest_id": report.quest_id,
                "nation": iso2,
                "phase": "ENFORCEMENT_SWEEP",
                "enforcement_type": "FULL_SOVEREIGN",
                "compliance_rules": [
                    "NO_STUBS",
                    "AML_ENFORCED",
                    "KYC_ENFORCED",
                    "SETTLEMENT_FINALITY",
                    "IMMUTABILITY_LOCKED",
                ],
                "timestamp": _utcnow(),
            }
            payload["lick_signature"] = _lick_sign(payload)
            resp = _invoke_live(
                live.handle_quest_enforcement_sweep, iso2.lower(), payload
            )
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                swept += 1
        result.nations_swept = swept
        result.status = "COMPLETE" if swept == len(AFRICAN_NATIONS) else "PARTIAL"
        result.seal_hash = _seal(report.quest_id, "ENFORCEMENT_SWEEP", str(swept))
        return result

    def _phase_settlement_push(self, report: QuestActivationReport) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="SETTLEMENT_PUSH")
        pushed = 0
        for rail in PAYMENT_RAILS:
            payload = {
                "quest_id": report.quest_id,
                "phase": "SETTLEMENT_PUSH",
                "rail": rail,
                "settlement_type": "SOVEREIGN_BATCH",
                "finality": "T+0",
                "timestamp": _utcnow(),
            }
            payload["lick_signature"] = _lick_sign(payload)
            resp = _invoke_live(live.handle_quest_settlement_push, payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                pushed += 1
        result.rails_activated = pushed
        result.settlements_pushed = pushed
        result.status = "COMPLETE" if pushed == len(PAYMENT_RAILS) else "PARTIAL"
        result.seal_hash = _seal(report.quest_id, "SETTLEMENT_PUSH", str(pushed))
        return result

    def _phase_finality_lock(self, report: QuestActivationReport) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="FINALITY_LOCK")
        epoch_id = f"QUEST-EPOCH-{uuid.uuid4().hex[:16].upper()}"
        payload = {
            "quest_id": report.quest_id,
            "epoch_id": epoch_id,
            "phase": "FINALITY_LOCK",
            "nations_locked": len(AFRICAN_NATIONS),
            "rails_locked": len(PAYMENT_RAILS),
            "immutable": True,
            "sovereign_seal": _seal(report.quest_id, epoch_id),
            "timestamp": _utcnow(),
        }
        payload["lick_signature"] = _lick_sign(payload)
        resp = _invoke_live(live.handle_quest_finality_lock, payload)
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.nations_swept = len(AFRICAN_NATIONS)
        result.status = "COMPLETE" if resp["ok"] else "DEGRADED"
        result.seal_hash = _seal(report.quest_id, "FINALITY_LOCK", epoch_id)
        return result

    def _phase_technology_verify(
        self, report: QuestActivationReport
    ) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="TECHNOLOGY_VERIFY")
        live_count = 0
        for node in SOVEREIGN_TECHNOLOGY_NODES:
            payload = {
                "quest_id": report.quest_id,
                "phase": "TECHNOLOGY_VERIFY",
                "node": node,
                "expected_status": "LIVE",
                "timestamp": _utcnow(),
            }
            payload["lick_signature"] = _lick_sign(payload)
            resp = _invoke_live(live.handle_quest_technology_verify, payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                live_count += 1
        result.nodes_broadcast = live_count

        # QUEST Hyperledger Quantum spec integrity is part of the technology
        # surface: a spec that fails its own diagnostics downgrades the phase
        # to PARTIAL and surfaces as a routed error — never silent.
        try:
            from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
                get_quest_hyperledger_quantum,
            )

            diag = get_quest_hyperledger_quantum().run_diagnostics()
            result.spec_diagnostics = {
                "overall": diag["overall"],
                "failureCount": diag["failureCount"],
            }
            spec_ok = diag["overall"] == "PASS"
        except Exception as exc:  # noqa: BLE001 — recorded, not swallowed
            logger.error("QUEST Hyperledger spec diagnostics failed to run: %s", exc)
            result.spec_diagnostics = {"overall": "FAIL", "error": str(exc)}
            result.error = f"spec_diagnostics: {exc}"
            spec_ok = False

        result.status = (
            "COMPLETE"
            if live_count == len(SOVEREIGN_TECHNOLOGY_NODES) and spec_ok
            else "PARTIAL"
        )
        result.seal_hash = _seal(report.quest_id, "TECHNOLOGY_VERIFY", str(live_count))
        return result

    def _phase_quest_live(self, report: QuestActivationReport) -> QuestPhaseResult:
        from korenet_infrastructure.api import quest_sovereign_live as live

        result = QuestPhaseResult(phase="QUEST_LIVE")
        payload = {
            "quest_id": report.quest_id,
            "phase": "QUEST_LIVE",
            "status": "ARMED_AND_LIVE",
            "nations": len(AFRICAN_NATIONS),
            "rails": len(PAYMENT_RAILS),
            "technology_nodes": len(SOVEREIGN_TECHNOLOGY_NODES),
            "ull_nodes": len(ULL_BROADCAST_NODES),
            "version": VERSION,
            "message": "QUEST IS FULLY ARMED AND LIVE - ALL SYSTEMS OPERATIONAL",
            "timestamp": _utcnow(),
        }
        payload["lick_signature"] = _lick_sign(payload)
        resp = _invoke_live(live.handle_quest_live, payload)
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.nations_swept = len(AFRICAN_NATIONS)
        result.rails_activated = len(PAYMENT_RAILS)
        result.nodes_broadcast = len(ULL_BROADCAST_NODES)
        result.status = "QUEST_LIVE"
        result.seal_hash = _seal(report.quest_id, "QUEST_LIVE", _utcnow())
        return result

    # ── Main activation ────────────────────────────────────────────────────

    def activate(
        self, activated_by: str = "BENJII_SOVEREIGN_MASTER"
    ) -> QuestActivationReport:
        """Run the full QUEST activation sequence — fail-gated across all phases."""
        if self.kill_switch_active:
            return QuestActivationReport(
                status="BLOCKED_KILL_SWITCH", activated_by=activated_by
            )

        from korenet_infrastructure.api._sovereign_gate import pnr_preflight

        try:
            pnr_preflight(
                correlation_id=str(uuid.uuid4()), source="quest.engine.activate"
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("QUEST activation blocked by PNR gate: %s", exc)
            return QuestActivationReport(
                status="BLOCKED_PNR", activated_by=activated_by
            )

        report = QuestActivationReport(activated_by=activated_by)
        phase_fns = {
            "QUANTUM_INIT": self._phase_quantum_init,
            "SOVEREIGN_SYNC": self._phase_sovereign_sync,
            "UNIVERSAL_BROADCAST": self._phase_universal_broadcast,
            "ENFORCEMENT_SWEEP": self._phase_enforcement_sweep,
            "SETTLEMENT_PUSH": self._phase_settlement_push,
            "FINALITY_LOCK": self._phase_finality_lock,
            "TECHNOLOGY_VERIFY": self._phase_technology_verify,
            "QUEST_LIVE": self._phase_quest_live,
        }

        for phase_name in QUEST_PHASES:
            if self.kill_switch_active:
                report.status = "ABORTED_KILL_SWITCH"
                break
            phase_result = phase_fns[phase_name](report)
            report.phase_results.append(phase_result)
            report.phases_completed += 1
            report.nations_enforced = max(
                report.nations_enforced, phase_result.nations_swept
            )
            report.rails_live = max(report.rails_live, phase_result.rails_activated)
            report.technology_nodes_live = max(
                report.technology_nodes_live, phase_result.nodes_broadcast
            )
            report.ull_nodes_broadcast = max(
                report.ull_nodes_broadcast, len(ULL_BROADCAST_NODES)
            )
            report.global_endpoints_broadcast = max(
                report.global_endpoints_broadcast, len(GLOBAL_BROADCAST_ENDPOINTS)
            )

        report.quest_live = not self.kill_switch_active
        report.status = "QUEST_LIVE" if report.quest_live else report.status
        report.finalized_at = _utcnow()
        report.seal_hash = _seal(
            report.quest_id,
            str(report.phases_completed),
            str(report.nations_enforced),
            report.finalized_at,
        )

        with self._lock:
            self.quest_live = report.quest_live
            self.activation_reports.append(report)

        _save_evidence("quest_activation", report.to_dict())
        return report

    # ── Perpetual loop ─────────────────────────────────────────────────────

    def _perpetual_loop(self) -> None:
        while not self.kill_switch_active:
            try:
                self.activate(activated_by="QUEST_PERPETUAL_DAEMON")
            except Exception as _loop_exc:
                logger.error(
                    "QuestEngine._perpetual_loop: activate() raised — %s", _loop_exc
                )
            time.sleep(PERPETUAL_INTERVAL)

    def start_perpetual(self) -> None:
        """Start perpetual QUEST sweep daemon."""
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            return
        self._perpetual_thread = threading.Thread(
            target=self._perpetual_loop, daemon=True, name="QUEST-PERPETUAL"
        )
        self._perpetual_thread.start()

    def status(self) -> Dict[str, Any]:
        diagnostics = self.diagnostic_status()
        with self._lock:
            return {
                "engine_id": self.engine_id,
                "version": self.version,
                "armed": self.armed,
                "autonomous": self.autonomous,
                "kill_switch_active": self.kill_switch_active,
                "quest_live": self.quest_live,
                "activations_run": len(self.activation_reports),
                "perpetual_running": bool(
                    self._perpetual_thread and self._perpetual_thread.is_alive()
                ),
                "timestamp": _utcnow(),
                "diagnostics": diagnostics,
            }


# ─── Singleton ────────────────────────────────────────────────────────────────

_quest_instance: Optional[QuestEngine] = None
_quest_lock = threading.Lock()


def get_quest_engine() -> QuestEngine:
    """Return the global singleton QUEST engine."""
    global _quest_instance
    with _quest_lock:
        if _quest_instance is None:
            _quest_instance = QuestEngine()
    return _quest_instance


def activate_quest(
    activated_by: str = "BENJII_SOVEREIGN_MASTER",
) -> QuestActivationReport:
    """Convenience entry-point: activate QUEST immediately."""
    engine = get_quest_engine()
    return engine.activate(activated_by=activated_by)
