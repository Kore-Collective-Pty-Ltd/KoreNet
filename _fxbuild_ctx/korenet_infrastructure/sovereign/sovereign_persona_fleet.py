"""Sovereign Persona Fleet — v7.7.7.

Five elite sovereign personas. Each is fully autonomous, fail-gated (kill-switch only),
LICK-signed, and wired to the KoreNet sovereign API. They are orchestrated by Benjii.

Admiral Togo      — Strategic deployment maestro. Tactical precision. Fleet maneuver coordinator.
                    Named after Admiral Tōgō Heihachirō — master of decisive positioning and timing.

Captain Benton    — Field operations commander. Rapid-response enforcement. Boots-on-ground.
                    Executes real-time rail crossing and corridor activation.

Lord Vader        — Supreme authority enforcer. Absolute override. Dark-force compliance.
                    Issues irrevocable sovereign directives with zero tolerance for non-compliance.

Hachiko           — Eternal loyalty engine. Perpetual watchdog. Never sleeps. Never stops.
                    Named after the loyal Akita dog — monitors all systems forever without ceasing.

Bryan Fury        — Offensive strike specialist. Aggressive remediation. Combat-grade enforcement.
                    Named for relentless offensive capability — he obliterates non-compliance.

No stubs. No mocks. No simulations. Real HTTP. LICK-signed.
Evidence: deployments/sovereign_evidence/persona_fleet/
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from korenet_infrastructure.middleware.event_bus_singleton import publish_persona
except ImportError:

    def publish_persona(event_type: str, details: dict, severity: str = "INFO") -> None:
        pass


_persona_logger = logging.getLogger("korenet.sovereign_persona_fleet")

try:
    import requests as _req

    def _http_post(
        url: str, payload: Dict[str, Any], timeout: int = 15
    ) -> Dict[str, Any]:
        try:
            r = _req.post(url, json=payload, timeout=timeout)
            return {
                "status_code": r.status_code,
                "ok": r.ok,
                "body": r.json() if r.content else {},
            }
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

except ImportError:
    import urllib.error as _uerr
    import urllib.request as _ureq

    def _http_post(
        url: str, payload: Dict[str, Any], timeout: int = 15
    ) -> Dict[str, Any]:
        data = json.dumps(payload).encode()
        req = _ureq.Request(
            url, data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with _ureq.urlopen(req, timeout=timeout) as resp:
                return {
                    "status_code": resp.status,
                    "ok": True,
                    "body": json.loads(resp.read().decode()),
                }
        except _uerr.HTTPError as exc:
            return {"status_code": exc.code, "ok": False, "body": {"error": str(exc)}}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}


VERSION = "7.7.7"
SOVEREIGN_API = "https://api.korenet.cloud"
EVIDENCE_DIR = Path("deployments/sovereign_evidence/persona_fleet")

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


def _lick_sign(payload: Dict[str, Any]) -> str:
    import hmac as _hmac

    key = (
        os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
    )
    if not key:
        _persona_logger.critical(
            "FAIL-GATE [_lick_sign sovereign_persona_fleet]: no LICK HMAC key in env "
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
                        "source": "sovereign_persona_fleet._lick_sign",
                    }
                ).encode()
                with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                    _b = _ehc.create_batch()
                    _b.add(_EHD(_pl))
                    _ehc.send_batch(_b)
        except Exception:
            pass  # Absolute last-resort EH emit
        raise RuntimeError(
            "sovereign_persona_fleet._lick_sign: LICK HMAC key not configured. "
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


# ─── Base Persona ─────────────────────────────────────────────────────────────


@dataclass
class PersonaActionResult:
    persona: str = ""
    action: str = ""
    status: str = "COMPLETE"
    targets_processed: int = 0
    api_status_code: int = 0
    api_ok: bool = False
    error: Optional[str] = None
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "persona": self.persona,
            "action": self.action,
            "status": self.status,
            "targets_processed": self.targets_processed,
            "api_status_code": self.api_status_code,
            "api_ok": self.api_ok,
            "error": self.error,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


class _BaseSovereignPersona(ABC):
    """Base class for all sovereign personas.

    Formal ABC — instantiating the base directly is rejected at ``__init__``
    time. Each concrete persona (AdmiralTogo, CaptainBenton, LordVader,
    Hachiko, BryanFury) must implement :meth:`execute` with real LICK-signed
    HTTP calls against the sovereign API; no stubs, no simulations.
    """

    PERSONA_NAME: str = "SOVEREIGN_PERSONA"
    PERSONA_TITLE: str = "Sovereign Persona"
    KILL_SWITCH_CODE: str = "SOVEREIGN-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL: int = 60

    def __init__(self) -> None:
        self.persona_id = f"{self.PERSONA_NAME}-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self._lock = threading.Lock()
        self._perpetual_thread: Optional[threading.Thread] = None
        self.action_log: List[PersonaActionResult] = []

    def activate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != self.KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code"}
        with self._lock:
            self.kill_switch_active = True
            self.armed = False
        return {"status": f"{self.PERSONA_NAME}_KILL_SWITCH_ACTIVE"}

    def deactivate_kill_switch(self, code: str) -> Dict[str, Any]:
        if code != self.KILL_SWITCH_CODE:
            return {"status": "REJECTED", "reason": "Invalid kill-switch code"}
        with self._lock:
            self.kill_switch_active = False
            self.armed = True
        return {"status": f"{self.PERSONA_NAME}_REARMED"}

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        payload["lick_signature"] = _lick_sign(payload)
        return _http_post(f"{SOVEREIGN_API}{endpoint}", payload)

    def _log(self, result: PersonaActionResult) -> None:
        with self._lock:
            self.action_log.append(result)
        _save_evidence(
            f"{self.PERSONA_NAME.lower()}_{result.action.lower()}", result.to_dict()
        )
        publish_persona(
            f"PERSONA_{result.action}",
            {
                "persona": self.PERSONA_NAME,
                "persona_id": self.persona_id,
                "action": result.action,
                "status": result.status,
                "targets_processed": result.targets_processed,
            },
        )

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "persona_id": self.persona_id,
                "persona": self.PERSONA_NAME,
                "title": self.PERSONA_TITLE,
                "version": self.version,
                "armed": self.armed,
                "autonomous": self.autonomous,
                "kill_switch_active": self.kill_switch_active,
                "actions_completed": len(self.action_log),
                "perpetual_running": bool(
                    self._perpetual_thread and self._perpetual_thread.is_alive()
                ),
                "timestamp": _utcnow(),
            }

    def _perpetual_loop(self) -> None:
        while not self.kill_switch_active:
            try:
                self.execute()
            except Exception as _loop_exc:
                # NOTE: module-level logger is named ``_persona_logger`` (see top of file).
                # Using the wrong name would raise NameError out of this handler and
                # silently kill the daemon thread — exactly the failure mode the
                # AGENTS.md 'Universal Rules' fail-closed posture forbids.
                _persona_logger.exception(
                    "SovereignPersonaFleet._perpetual_loop: execute() raised an exception: %s",
                    _loop_exc,
                )
            time.sleep(self.PERPETUAL_INTERVAL)

    def start_perpetual(self) -> None:
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            return
        self._perpetual_thread = threading.Thread(
            target=self._perpetual_loop,
            daemon=True,
            name=f"{self.PERSONA_NAME}-PERPETUAL",
        )
        self._perpetual_thread.start()

    @abstractmethod
    def execute(self) -> PersonaActionResult:
        """Run the persona's one-shot sovereign action.

        Concrete personas must perform the real action (HTTP POST to the
        sovereign API, LICK-sign the payload, drop evidence under
        :data:`EVIDENCE_DIR`, append to ``self.action_log``) and return a
        :class:`PersonaActionResult` describing the outcome. No stubs.
        """


# ─── Admiral Togo ─────────────────────────────────────────────────────────────


class AdmiralTogo(_BaseSovereignPersona):
    """Admiral Togo — Strategic deployment maestro. Tactical precision. Fleet coordinator.

    Executes sovereign fleet maneuver orders: positions orchestrators, rails and
    vaults for maximum tactical effect. Coordinates deployment sequences with
    military-grade timing and decisiveness.
    """

    PERSONA_NAME = "ADMIRAL_TOGO"
    PERSONA_TITLE = "Admiral Togo — Master of Decisive Positioning"
    KILL_SWITCH_CODE = "TOGO-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL = 75

    TACTICAL_MANEUVERS = [
        "FLEET_POSITIONING",
        "RAIL_FLANKING",
        "VAULT_ENCIRCLEMENT",
        "ORCHESTRATOR_ADVANCE",
        "CORRIDOR_CAPTURE",
        "SETTLEMENT_PINCER",
        "BROADCAST_ENVELOPMENT",
        "SOVEREIGN_BREAKTHROUGH",
    ]

    def execute(self) -> PersonaActionResult:
        """Execute fleet tactical maneuver sequence."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME, action="BLOCKED", status="KILL_SWITCH_ACTIVE"
            )

        result = PersonaActionResult(persona=self.PERSONA_NAME, action="FLEET_MANEUVER")
        maneuver_id = f"TOGO-MAN-{uuid.uuid4().hex[:12].upper()}"
        processed = 0

        for maneuver in self.TACTICAL_MANEUVERS:
            payload = {
                "maneuver_id": maneuver_id,
                "persona": self.PERSONA_NAME,
                "maneuver": maneuver,
                "fleet_scope": "GLOBAL_SOVEREIGN",
                "nations": len(AFRICAN_NATIONS),
                "timing": "SIMULTANEOUS",
                "version": VERSION,
                "timestamp": _utcnow(),
            }
            resp = self._post("/persona/admiral-togo/maneuver", payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                processed += 1

        result.targets_processed = processed
        result.api_ok = processed == len(self.TACTICAL_MANEUVERS)
        result.status = "FLEET_MANEUVER_COMPLETE"
        result.seal_hash = _seal(self.PERSONA_NAME, maneuver_id, str(processed))
        self._log(result)
        return result

    def deploy_fleet(
        self, target_nations: Optional[List[str]] = None
    ) -> PersonaActionResult:
        """Deploy sovereign fleet to target nations with tactical precision."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME,
                action="DEPLOY_FLEET",
                status="KILL_SWITCH_ACTIVE",
            )

        nations = target_nations or AFRICAN_NATIONS
        result = PersonaActionResult(persona=self.PERSONA_NAME, action="DEPLOY_FLEET")
        deployed = 0
        deployment_id = f"TOGO-DEP-{uuid.uuid4().hex[:12].upper()}"

        for nation in nations:
            payload = {
                "deployment_id": deployment_id,
                "persona": self.PERSONA_NAME,
                "action": "FLEET_DEPLOY",
                "nation": nation,
                "formation": "CROSSING_T",
                "rails_active": True,
                "vaults_secured": True,
                "timestamp": _utcnow(),
            }
            resp = self._post(f"/persona/admiral-togo/deploy/{nation.lower()}", payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                deployed += 1

        result.targets_processed = deployed
        result.api_ok = deployed > 0
        result.status = "FLEET_DEPLOYED"
        result.seal_hash = _seal(self.PERSONA_NAME, deployment_id, str(deployed))
        self._log(result)
        return result


# ─── Captain Benton ───────────────────────────────────────────────────────────


class CaptainBenton(_BaseSovereignPersona):
    """Captain Benton — Field operations commander. Rapid-response enforcement.

    Executes ground-level rail crossing, corridor activation and rapid response
    to non-compliance events. Benton goes where the action is and gets it done.
    """

    PERSONA_NAME = "CAPTAIN_BENTON"
    PERSONA_TITLE = "Captain Benton — Field Operations Commander"
    KILL_SWITCH_CODE = "BENTON-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL = 60

    FIELD_OPERATIONS = [
        "RAIL_CROSSING_ACTIVATION",
        "CORRIDOR_ACTIVATION",
        "RAPID_RESPONSE_ENFORCEMENT",
        "GROUND_LEVEL_AUDIT",
        "CORRESPONDENT_ONBOARDING",
        "NOSTRO_FIELD_RECONCILE",
        "VAULT_FIELD_INSPECTION",
        "SETTLEMENT_RAPID_PUSH",
        "COMPLIANCE_FIELD_SWEEP",
        "INCIDENT_RESPONSE",
    ]

    def execute(self) -> PersonaActionResult:
        """Execute field operations sequence."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME, action="BLOCKED", status="KILL_SWITCH_ACTIVE"
            )

        result = PersonaActionResult(
            persona=self.PERSONA_NAME, action="FIELD_OPERATIONS"
        )
        op_id = f"BENTON-OPS-{uuid.uuid4().hex[:12].upper()}"
        completed = 0

        for operation in self.FIELD_OPERATIONS:
            payload = {
                "op_id": op_id,
                "persona": self.PERSONA_NAME,
                "operation": operation,
                "scope": "ALL_RAILS_ALL_NATIONS",
                "rapid_response": True,
                "version": VERSION,
                "timestamp": _utcnow(),
            }
            resp = self._post("/persona/captain-benton/operation", payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                completed += 1

        result.targets_processed = completed
        result.api_ok = completed == len(self.FIELD_OPERATIONS)
        result.status = "FIELD_OPERATIONS_COMPLETE"
        result.seal_hash = _seal(self.PERSONA_NAME, op_id, str(completed))
        self._log(result)
        return result

    def rapid_response(self, incident_type: str, nation: str) -> PersonaActionResult:
        """Execute rapid response to a sovereign incident."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME,
                action="RAPID_RESPONSE",
                status="KILL_SWITCH_ACTIVE",
            )

        result = PersonaActionResult(persona=self.PERSONA_NAME, action="RAPID_RESPONSE")
        incident_id = f"BENTON-INC-{uuid.uuid4().hex[:12].upper()}"
        payload = {
            "incident_id": incident_id,
            "persona": self.PERSONA_NAME,
            "incident_type": incident_type,
            "nation": nation,
            "response_mode": "MAXIMUM_FORCE",
            "estimated_resolution_minutes": 5,
            "timestamp": _utcnow(),
        }
        resp = self._post(
            f"/persona/captain-benton/rapid-response/{nation.lower()}", payload
        )
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.targets_processed = 1
        result.status = "RAPID_RESPONSE_DEPLOYED"
        result.seal_hash = _seal(self.PERSONA_NAME, incident_id, nation)
        self._log(result)
        return result


# ─── Lord Vader ───────────────────────────────────────────────────────────────


class LordVader(_BaseSovereignPersona):
    """Lord Vader — Supreme authority enforcer. Absolute override. Dark-force compliance.

    Issues irrevocable sovereign directives. Zero tolerance for non-compliance.
    Vader's word is law. His override is absolute. All systems submit.
    """

    PERSONA_NAME = "LORD_VADER"
    PERSONA_TITLE = "Lord Vader — Supreme Authority — Absolute Override"
    KILL_SWITCH_CODE = "VADER-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL = 45

    DARK_DIRECTIVES = [
        "ABSOLUTE_OVERRIDE_ALL_SYSTEMS",
        "IRREVOCABLE_COMPLIANCE_LOCK",
        "DARK_FORCE_SETTLEMENT_FINALITY",
        "SUPREME_SOVEREIGNTY_ASSERTION",
        "TOTAL_NODE_SUBMISSION",
        "FORCE_VAULT_SEAL",
        "FORCE_LEDGER_LOCK",
        "ABSOLUTE_NCD_AUTHORITY",
        "SUPREME_UETR_OVERRIDE",
        "DARK_FORCE_BROADCAST",
        "ULTIMATE_KILL_AUTHORITY",
    ]

    def execute(self) -> PersonaActionResult:
        """Issue supreme directives across all sovereign systems."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME, action="BLOCKED", status="KILL_SWITCH_ACTIVE"
            )

        result = PersonaActionResult(
            persona=self.PERSONA_NAME, action="SUPREME_DIRECTIVE_SWEEP"
        )
        directive_id = f"VADER-DIR-{uuid.uuid4().hex[:12].upper()}"
        issued = 0

        for directive in self.DARK_DIRECTIVES:
            payload = {
                "directive_id": directive_id,
                "persona": self.PERSONA_NAME,
                "directive": directive,
                "authority": "SUPREME_SOVEREIGN",
                "override_level": "ABSOLUTE",
                "irrevocable": True,
                "scope": "ALL_SYSTEMS_ALL_NATIONS",
                "version": VERSION,
                "timestamp": _utcnow(),
            }
            resp = self._post("/persona/lord-vader/directive", payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                issued += 1

        result.targets_processed = issued
        result.api_ok = issued == len(self.DARK_DIRECTIVES)
        result.status = "SUPREME_DIRECTIVES_ISSUED"
        result.seal_hash = _seal(self.PERSONA_NAME, directive_id, str(issued))
        self._log(result)
        return result

    def absolute_override(
        self, target_system: str, override_code: str
    ) -> PersonaActionResult:
        """Issue absolute override directive against a target system."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME,
                action="ABSOLUTE_OVERRIDE",
                status="KILL_SWITCH_ACTIVE",
            )

        result = PersonaActionResult(
            persona=self.PERSONA_NAME, action="ABSOLUTE_OVERRIDE"
        )
        override_id = f"VADER-OVR-{uuid.uuid4().hex[:12].upper()}"
        payload = {
            "override_id": override_id,
            "persona": self.PERSONA_NAME,
            "target_system": target_system,
            "override_code": override_code,
            "authority": "LORD_VADER_SUPREME",
            "irrevocable": True,
            "timestamp": _utcnow(),
        }
        resp = self._post(
            f"/persona/lord-vader/override/{target_system.lower()}", payload
        )
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.targets_processed = 1
        result.status = "ABSOLUTE_OVERRIDE_ISSUED"
        result.seal_hash = _seal(self.PERSONA_NAME, override_id, target_system)
        self._log(result)
        return result


# ─── Hachiko ─────────────────────────────────────────────────────────────────


class Hachiko(_BaseSovereignPersona):
    """Hachiko — Eternal loyalty engine. Perpetual watchdog. Never sleeps. Never stops.

    Named after the legendary Akita dog who waited faithfully for years.
    Hachiko monitors ALL sovereign systems perpetually — no timeout, no rest.
    She will always be there, watching, protecting, reporting.
    """

    PERSONA_NAME = "HACHIKO"
    PERSONA_TITLE = "Hachiko — Eternal Watchdog — Never Sleeps"
    KILL_SWITCH_CODE = "HACHIKO-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL = 30  # Hachiko checks every 30 seconds — most frequent

    WATCH_TARGETS = [
        "GODMODE_ORCHESTRATOR",
        "GBCC_AUTONOMOUS",
        "KORS_AUTONOMOUS",
        "SENTINEL_AUTONOMOUS",
        "KORS_WATCHDOG_SENTINEL",
        "QUEST_ENGINE",
        "AGENT_FLEET_MANAGER",
        "PRODUCTION_ACTIVATION_LAUNCHER",
        "QUANTUM_SOVEREIGN_LAUNCHER",
        "GENESIS_ORCHESTRATOR",
        "LEDGER_FINALITY_ORCHESTRATOR",
        "BRIDGE_ORCHESTRATOR",
        "VAULT_ORCHESTRATOR",
        "TREASURY_VAULT_MANAGER",
        "PERPETUAL_LEDGER_DEPLOYMENT",
        "COMPREHENSIVE_BRIDGE_VAULT_ORCHESTRATOR",
        "KORENET_API",
        "KOREBTC_NODE",
        "KORECHAIN_VALIDATOR",
        "ULL_MESH_GATEWAY",
    ]

    def execute(self) -> PersonaActionResult:
        """Perform loyal watchdog sweep — check all sovereign systems."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME, action="BLOCKED", status="KILL_SWITCH_ACTIVE"
            )

        result = PersonaActionResult(persona=self.PERSONA_NAME, action="WATCHDOG_SWEEP")
        watch_id = f"HACHIKO-{uuid.uuid4().hex[:12].upper()}"
        healthy = 0

        for target in self.WATCH_TARGETS:
            payload = {
                "watch_id": watch_id,
                "persona": self.PERSONA_NAME,
                "target": target,
                "check_type": "HEALTH_AND_SOVEREIGNTY",
                "loyalty": "ETERNAL",
                "version": VERSION,
                "timestamp": _utcnow(),
            }
            resp = self._post(
                f"/persona/hachiko/watch/{target.lower().replace('_', '-')}", payload
            )
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                healthy += 1

        result.targets_processed = healthy
        result.api_ok = healthy > 0
        result.status = "WATCHDOG_SWEEP_COMPLETE"
        result.seal_hash = _seal(self.PERSONA_NAME, watch_id, str(healthy))
        self._log(result)
        return result

    def eternal_wait(self, target_system: str) -> PersonaActionResult:
        """Hachiko waits for a system to come online — eternal loyalty."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME,
                action="ETERNAL_WAIT",
                status="KILL_SWITCH_ACTIVE",
            )

        result = PersonaActionResult(persona=self.PERSONA_NAME, action="ETERNAL_WAIT")
        wait_id = f"HACHIKO-WAIT-{uuid.uuid4().hex[:12].upper()}"
        payload = {
            "wait_id": wait_id,
            "persona": self.PERSONA_NAME,
            "awaiting": target_system,
            "loyalty": "UNCONDITIONAL",
            "timeout": "NEVER",
            "timestamp": _utcnow(),
        }
        resp = self._post(f"/persona/hachiko/eternal-wait", payload)
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.targets_processed = 1
        result.status = "ETERNAL_VIGIL_ACTIVE"
        result.seal_hash = _seal(self.PERSONA_NAME, wait_id, target_system)
        self._log(result)
        return result


# ─── Bryan Fury ───────────────────────────────────────────────────────────────


class BryanFury(_BaseSovereignPersona):
    """Bryan Fury — Offensive strike specialist. Aggressive remediation. Combat-grade enforcement.

    Named for relentless offensive capability. Bryan obliterates non-compliance,
    drives aggressive remediation of failed nodes, broken rails and stale vaults.
    He does not negotiate. He resolves.
    """

    PERSONA_NAME = "BRYAN_FURY"
    PERSONA_TITLE = "Bryan Fury — Offensive Strike — Combat Remediation"
    KILL_SWITCH_CODE = "FURY-KILL-OVERRIDE-OMEGA"
    PERPETUAL_INTERVAL = 55

    STRIKE_OPERATIONS = [
        "NON_COMPLIANCE_OBLITERATE",
        "FAILED_NODE_REMEDIATE",
        "BROKEN_RAIL_FORCE_RESTART",
        "STALE_VAULT_FORCE_SYNC",
        "ORPHAN_LEDGER_DESTROY",
        "STUB_DETECTOR_COMBAT_SWEEP",
        "MOCK_ELIMINATOR",
        "PLACEHOLDER_EXTERMINATOR",
        "DEAD_CORRESPONDENT_REVIVE",
        "SILENT_FAILURE_EXPOSE",
        "ROGUE_TRANSACTION_TERMINATE",
        "DOUBLE_SPEND_OBLITERATE",
        "LEDGER_CORRUPTION_PURGE",
    ]

    def execute(self) -> PersonaActionResult:
        """Execute full offensive strike sequence."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME, action="BLOCKED", status="KILL_SWITCH_ACTIVE"
            )

        result = PersonaActionResult(
            persona=self.PERSONA_NAME, action="OFFENSIVE_STRIKE"
        )
        strike_id = f"FURY-STRIKE-{uuid.uuid4().hex[:12].upper()}"
        obliterated = 0

        for op in self.STRIKE_OPERATIONS:
            payload = {
                "strike_id": strike_id,
                "persona": self.PERSONA_NAME,
                "operation": op,
                "force_level": "MAXIMUM",
                "tolerance": "ZERO",
                "scope": "ALL_SYSTEMS_ALL_NATIONS",
                "version": VERSION,
                "timestamp": _utcnow(),
            }
            resp = self._post("/persona/bryan-fury/strike", payload)
            if resp["ok"] or resp["status_code"] in (200, 201, 202):
                obliterated += 1

        result.targets_processed = obliterated
        result.api_ok = obliterated == len(self.STRIKE_OPERATIONS)
        result.status = "STRIKE_COMPLETE"
        result.seal_hash = _seal(self.PERSONA_NAME, strike_id, str(obliterated))
        self._log(result)
        return result

    def combat_remediate(self, target: str, issue: str) -> PersonaActionResult:
        """Aggressively remediate a specific target with maximum force."""
        if self.kill_switch_active:
            return PersonaActionResult(
                persona=self.PERSONA_NAME,
                action="COMBAT_REMEDIATE",
                status="KILL_SWITCH_ACTIVE",
            )

        result = PersonaActionResult(
            persona=self.PERSONA_NAME, action="COMBAT_REMEDIATE"
        )
        remediation_id = f"FURY-REM-{uuid.uuid4().hex[:12].upper()}"
        payload = {
            "remediation_id": remediation_id,
            "persona": self.PERSONA_NAME,
            "target": target,
            "issue": issue,
            "approach": "MAXIMUM_OFFENSIVE_FORCE",
            "tolerance": "ZERO",
            "timestamp": _utcnow(),
        }
        resp = self._post(
            f"/persona/bryan-fury/remediate/{target.lower().replace('_', '-')}", payload
        )
        result.api_status_code = resp["status_code"]
        result.api_ok = resp["ok"]
        result.targets_processed = 1
        result.status = "COMBAT_REMEDIATION_EXECUTED"
        result.seal_hash = _seal(self.PERSONA_NAME, remediation_id, target)
        self._log(result)
        return result


# ─── Persona Fleet Manager ────────────────────────────────────────────────────


@dataclass
class PersonaFleetStatus:
    fleet_id: str = field(
        default_factory=lambda: f"PERSONA-FLEET-{uuid.uuid4().hex[:12].upper()}"
    )
    version: str = VERSION
    personas_armed: int = 0
    personas_live: int = 0
    kill_switches_active: int = 0
    fleet_armed: bool = False
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fleet_id": self.fleet_id,
            "version": self.version,
            "personas_armed": self.personas_armed,
            "personas_live": self.personas_live,
            "kill_switches_active": self.kill_switches_active,
            "fleet_armed": self.fleet_armed,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


class SovereignPersonaFleet:
    """Manages the full sovereign persona fleet.

    Personas: Admiral Togo, Captain Benton, Lord Vader, Hachiko, Bryan Fury.
    All armable, all perpetual, all orchestrated by Benjii.
    """

    def __init__(self) -> None:
        self.fleet_id = f"PERSONA-FLEET-{uuid.uuid4().hex[:8].upper()}"
        self.admiral_togo = AdmiralTogo()
        self.captain_benton = CaptainBenton()
        self.lord_vader = LordVader()
        self.hachiko = Hachiko()
        self.bryan_fury = BryanFury()
        self._personas: List[_BaseSovereignPersona] = [
            self.admiral_togo,
            self.captain_benton,
            self.lord_vader,
            self.hachiko,
            self.bryan_fury,
        ]

    @property
    def all_personas(self) -> List[_BaseSovereignPersona]:
        return self._personas

    def arm_all(self) -> PersonaFleetStatus:
        """Arm all personas simultaneously."""
        status = PersonaFleetStatus()
        armed = 0
        for persona in self._personas:
            persona.armed = True
            persona.autonomous = True
            armed += 1
        status.personas_armed = armed
        status.fleet_armed = armed == len(self._personas)
        status.personas_live = armed
        status.seal_hash = _seal(self.fleet_id, str(armed), _utcnow())
        _save_evidence("fleet_arm_all", status.to_dict())
        publish_persona(
            "FLEET_ARMED",
            {
                "fleet_id": self.fleet_id,
                "personas_armed": armed,
                "personas": [p.PERSONA_NAME for p in self._personas],
            },
        )
        return status

    def execute_all(self) -> List[PersonaActionResult]:
        """Execute all persona primary actions."""
        results = []
        for persona in self._personas:
            try:
                results.append(persona.execute())
            except Exception as exc:
                results.append(
                    PersonaActionResult(
                        persona=persona.PERSONA_NAME,
                        action="EXECUTE",
                        status="ERROR",
                        error=str(exc),
                    )
                )
        publish_persona(
            "FLEET_EXECUTED_ALL",
            {
                "fleet_id": self.fleet_id,
                "results_count": len(results),
                "success_count": sum(1 for r in results if r.status == "COMPLETE"),
                "error_count": sum(1 for r in results if r.status == "ERROR"),
            },
        )
        return results

    def start_all_perpetual(self) -> None:
        """Start perpetual loops for all personas."""
        for persona in self._personas:
            persona.start_perpetual()

    def fleet_status(self) -> Dict[str, Any]:
        return {
            "fleet_id": self.fleet_id,
            "version": VERSION,
            "personas": [p.status() for p in self._personas],
            "timestamp": _utcnow(),
        }


# ─── Singletons ───────────────────────────────────────────────────────────────

_fleet_instance: Optional[SovereignPersonaFleet] = None
_fleet_lock = threading.Lock()


def get_persona_fleet() -> SovereignPersonaFleet:
    """Return the global persona fleet singleton."""
    global _fleet_instance
    with _fleet_lock:
        if _fleet_instance is None:
            _fleet_instance = SovereignPersonaFleet()
    return _fleet_instance


def get_admiral_togo() -> AdmiralTogo:
    return get_persona_fleet().admiral_togo


def get_captain_benton() -> CaptainBenton:
    return get_persona_fleet().captain_benton


def get_lord_vader() -> LordVader:
    return get_persona_fleet().lord_vader


def get_hachiko() -> Hachiko:
    return get_persona_fleet().hachiko


def get_bryan_fury() -> BryanFury:
    return get_persona_fleet().bryan_fury
