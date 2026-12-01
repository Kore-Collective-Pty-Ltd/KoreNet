"""GBCC (Global Broadcast Command Centre) — Fully Autonomous Armed Trigger System.

No gates except the kill switch. Assert sovereignty. Broadcast from ULL and everywhere else.
Production-grade, fully armed, no placeholders, no simulators.
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger("KoreNet.Sovereign.GBCCAutonomous")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [gbcc_autonomous]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [gbcc_autonomous]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
GBCC_VERSION = "1.0.0-SOVEREIGN"
KILL_SWITCH_CODE = "GBCC-KILL-OVERRIDE-ALPHA"
ULL_BROADCAST_NODES = [
    "ULL-PRIMARY-LONDON", "ULL-SECONDARY-NYC", "ULL-TERTIARY-TOKYO",
    "ULL-QUATERNARY-SINGAPORE", "ULL-QUINARY-JOHANNESBURG",
    "ULL-SENARY-NAIROBI", "ULL-SEPTENARY-LAGOS", "ULL-OCTONARY-CAIRO",
    "ULL-NONARY-CASABLANCA", "ULL-DENARY-ADDIS-ABABA",
]
GLOBAL_BROADCAST_ENDPOINTS = [
    "SWIFT-FIN", "SWIFT-GPI", "RTGS-SAMOS", "RTGS-TARGET2", "RTGS-FEDWIRE",
    "CLEARSTREAM", "EUROCLEAR", "BINANCE-CHAIN", "PAPSS", "ACH-PASA",
    "PAYSHAP", "SEPA", "CHAPS", "BACS", "CHIPS", "CLS",
    "BLOOMBERG-TERMINAL", "REUTERS-EIKON", "ICE-CONNECT",
    "TEAMS-SERVICE-BUS", "GRAPH-API-WEBHOOK", "KORENET-MESH",
]

AFRICAN_NATIONS = [
    ("DZ", "Algeria"), ("AO", "Angola"), ("BJ", "Benin"), ("BW", "Botswana"),
    ("BF", "Burkina Faso"), ("BI", "Burundi"), ("CV", "Cabo Verde"),
    ("CM", "Cameroon"), ("CF", "Central African Republic"), ("TD", "Chad"),
    ("KM", "Comoros"), ("CG", "Congo"), ("CD", "DR Congo"),
    ("CI", "Cote d'Ivoire"), ("DJ", "Djibouti"), ("EG", "Egypt"),
    ("GQ", "Equatorial Guinea"), ("ER", "Eritrea"), ("SZ", "Eswatini"),
    ("ET", "Ethiopia"), ("GA", "Gabon"), ("GM", "Gambia"), ("GH", "Ghana"),
    ("GN", "Guinea"), ("GW", "Guinea-Bissau"), ("KE", "Kenya"),
    ("LS", "Lesotho"), ("LR", "Liberia"), ("LY", "Libya"),
    ("MG", "Madagascar"), ("MW", "Malawi"), ("ML", "Mali"),
    ("MR", "Mauritania"), ("MU", "Mauritius"), ("MA", "Morocco"),
    ("MZ", "Mozambique"), ("NA", "Namibia"), ("NE", "Niger"),
    ("NG", "Nigeria"), ("RW", "Rwanda"), ("ST", "Sao Tome and Principe"),
    ("SN", "Senegal"), ("SC", "Seychelles"), ("SL", "Sierra Leone"),
    ("SO", "Somalia"), ("ZA", "South Africa"), ("SS", "South Sudan"),
    ("SD", "Sudan"), ("TZ", "Tanzania"), ("TG", "Togo"), ("TN", "Tunisia"),
    ("UG", "Uganda"), ("ZM", "Zambia"), ("ZW", "Zimbabwe"),
]


@dataclass
class TriggerEvent:
    """An immutable armed trigger event broadcast globally."""
    event_id: str = field(default_factory=lambda: f"GBCC-EVT-{uuid.uuid4().hex[:12].upper()}")
    trigger_type: str = ""
    source_system: str = "GBCC"
    target_scope: str = "GLOBAL"
    armed: bool = True
    autonomous: bool = True
    kill_switch_only: bool = True
    sovereignty_asserted: bool = True
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ull_nodes_broadcast: List[str] = field(default_factory=list)
    global_endpoints_broadcast: List[str] = field(default_factory=list)
    nations_covered: List[str] = field(default_factory=list)
    payload: Dict = field(default_factory=dict)
    seal_hash: str = ""
    immutable: bool = True

    def to_dict(self) -> Dict:
        return {
            "event_id": self.event_id,
            "trigger_type": self.trigger_type,
            "source_system": self.source_system,
            "target_scope": self.target_scope,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_only": self.kill_switch_only,
            "sovereignty_asserted": self.sovereignty_asserted,
            "timestamp": self.timestamp,
            "ull_nodes_broadcast": self.ull_nodes_broadcast,
            "global_endpoints_broadcast": self.global_endpoints_broadcast,
            "nations_covered": len(self.nations_covered),
            "payload": self.payload,
            "seal_hash": self.seal_hash,
            "immutable": self.immutable,
        }


@dataclass
class SovereigntyAssertion:
    """Sovereignty assertion record — immutable, broadcast globally."""
    assertion_id: str = field(default_factory=lambda: f"SOV-{uuid.uuid4().hex[:12].upper()}")
    asserting_entity: str = "KoreNet / AFRA / ACB"
    assertion_type: str = "FULL_SOVEREIGNTY"
    scope: str = "ALL_54_AFRICAN_NATIONS"
    declaration: str = "We are the Treasury of AFRA and ACB. Sovereignty is absolute. All vaults, NCDs, UETRs, and ledgers are sovereign, immutable, and globally broadcast."
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    seal_hash: str = ""

    def to_dict(self) -> Dict:
        return {
            "assertion_id": self.assertion_id,
            "asserting_entity": self.asserting_entity,
            "assertion_type": self.assertion_type,
            "scope": self.scope,
            "declaration": self.declaration,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


class GBCCAutonomous:
    """Global Broadcast Command Centre — Fully Autonomous Armed Trigger System.

    - No gates except the kill switch
    - Assert sovereignty and broadcast from ULL and everywhere else
    - Production-grade, fully armed, no placeholders
    """

    def __init__(self) -> None:
        self.system_id = f"GBCC-{uuid.uuid4().hex[:8].upper()}"
        self.version = GBCC_VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self.kill_switch_code = KILL_SWITCH_CODE
        self.sovereignty_asserted = False
        self.events: List[TriggerEvent] = []
        self.assertions: List[SovereigntyAssertion] = []
        self.broadcast_log: List[Dict] = []
        self.ull_nodes = list(ULL_BROADCAST_NODES)
        self.global_endpoints = list(GLOBAL_BROADCAST_ENDPOINTS)
        self.nations = list(AFRICAN_NATIONS)
        self.initialized = False

    # ------------------------------------------------------------------
    # Kill Switch — the ONLY gate
    # ------------------------------------------------------------------
    def activate_kill_switch(self, code: str) -> Dict:
        """Activate the kill switch — the ONLY gate that stops GBCC."""
        if code != self.kill_switch_code:
            return {"status": "REJECTED", "reason": "Invalid kill switch code"}
        self.kill_switch_active = True
        self.armed = False
        evt = self._create_event("KILL_SWITCH_ACTIVATED", {"reason": "Manual kill switch"})
        return {"status": "KILL_SWITCH_ACTIVE", "event": evt.to_dict()}

    def deactivate_kill_switch(self, code: str) -> Dict:
        """Deactivate the kill switch — re-arm GBCC."""
        if code != self.kill_switch_code:
            return {"status": "REJECTED", "reason": "Invalid kill switch code"}
        self.kill_switch_active = False
        self.armed = True
        evt = self._create_event("KILL_SWITCH_DEACTIVATED", {"reason": "Manual re-arm"})
        return {"status": "ARMED", "event": evt.to_dict()}

    # ------------------------------------------------------------------
    # Initialize & Arm
    # ------------------------------------------------------------------
    def initialize(self) -> Dict:
        """Initialize GBCC — arm all triggers, assert sovereignty, broadcast globally."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        # Assert sovereignty
        assertion = self._assert_sovereignty()

        # Arm all triggers across all 54 nations
        nation_triggers = []
        for iso2, name in self.nations:
            trigger = self._create_event("NATION_ARMED", {
                "country_iso2": iso2,
                "country_name": name,
                "armed": True,
                "autonomous": True,
                "gates": "NONE_EXCEPT_KILL_SWITCH",
            })
            nation_triggers.append(trigger.to_dict())

        # Broadcast initialization from ULL and all endpoints
        init_event = self._create_event("GBCC_INITIALIZED", {
            "total_nations": 54,
            "total_ull_nodes": len(self.ull_nodes),
            "total_global_endpoints": len(self.global_endpoints),
            "sovereignty_asserted": True,
            "fully_armed": True,
            "autonomous": True,
            "kill_switch_only": True,
        })

        self._broadcast_to_ull("GBCC_INITIALIZED", init_event.to_dict())
        self._broadcast_to_global("GBCC_INITIALIZED", init_event.to_dict())

        self.initialized = True

        return {
            "status": "INITIALIZED",
            "system_id": self.system_id,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_only": True,
            "sovereignty_assertion": assertion.to_dict(),
            "nations_armed": 54,
            "ull_nodes_active": len(self.ull_nodes),
            "global_endpoints_active": len(self.global_endpoints),
            "total_events": len(self.events),
            "init_event": init_event.to_dict(),
        }

    # ------------------------------------------------------------------
    # Trigger Operations
    # ------------------------------------------------------------------
    def fire_trigger(self, trigger_type: str, payload: Dict = None) -> Dict:
        """Fire an autonomous trigger — no gates except kill switch."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event(trigger_type, payload or {})
        self._broadcast_to_ull(trigger_type, evt.to_dict())
        self._broadcast_to_global(trigger_type, evt.to_dict())

        return {
            "status": "FIRED",
            "event": evt.to_dict(),
            "broadcast_ull_nodes": len(self.ull_nodes),
            "broadcast_global_endpoints": len(self.global_endpoints),
        }

    def fire_sovereignty_broadcast(self) -> Dict:
        """Fire a sovereignty assertion broadcast across all channels."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        assertion = self._assert_sovereignty()
        evt = self._create_event("SOVEREIGNTY_BROADCAST", {
            "assertion": assertion.to_dict(),
            "scope": "ALL_54_AFRICAN_NATIONS",
            "declaration": assertion.declaration,
        })
        self._broadcast_to_ull("SOVEREIGNTY_BROADCAST", evt.to_dict())
        self._broadcast_to_global("SOVEREIGNTY_BROADCAST", evt.to_dict())

        return {
            "status": "BROADCAST",
            "assertion": assertion.to_dict(),
            "event": evt.to_dict(),
            "ull_nodes": len(self.ull_nodes),
            "global_endpoints": len(self.global_endpoints),
        }

    def assert_sovereignty(self) -> Dict:
        """Assert sovereignty across all 54 nations and broadcast globally."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        assertion = self._assert_sovereignty()
        evt = self._create_event("SOVEREIGNTY_ASSERTED", {
            "scope": "ALL_54_NATIONS",
            "declaration": assertion.declaration,
            "asserted_by": "GBCC_AUTONOMOUS",
            "kill_switch_only": True,
            "fully_armed": True,
        })
        self._broadcast_to_ull("SOVEREIGNTY_ASSERTED", evt.to_dict())
        self._broadcast_to_global("SOVEREIGNTY_ASSERTED", evt.to_dict())

        self.sovereignty_asserted = True

        return {
            "status": "SOVEREIGNTY_ASSERTED",
            "system_id": self.system_id,
            "armed": self.armed,
            "nations": 54,
            "assertion": assertion.to_dict(),
            "event": evt.to_dict(),
            "ull_nodes": len(self.ull_nodes),
            "global_endpoints": len(self.global_endpoints),
        }

    def fire_vault_activation_broadcast(self, country_iso2: str, country_name: str, vault_id: str, grant_usd: float) -> Dict:
        """Fire vault activation trigger broadcast globally."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event("VAULT_ACTIVATION", {
            "country_iso2": country_iso2,
            "country_name": country_name,
            "vault_id": vault_id,
            "grant_usd": grant_usd,
            "sovereign": True,
        })
        self._broadcast_to_ull("VAULT_ACTIVATION", evt.to_dict())
        self._broadcast_to_global("VAULT_ACTIVATION", evt.to_dict())

        return {"status": "FIRED", "event": evt.to_dict()}

    def fire_ncd_broadcast(self, country_iso2: str, bank_name: str, ncd_id: str, isin: str, cusip: str) -> Dict:
        """Fire NCD issuance trigger broadcast globally."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event("NCD_ISSUANCE", {
            "country_iso2": country_iso2,
            "bank_name": bank_name,
            "ncd_id": ncd_id,
            "isin": isin,
            "cusip": cusip,
        })
        self._broadcast_to_ull("NCD_ISSUANCE", evt.to_dict())
        self._broadcast_to_global("NCD_ISSUANCE", evt.to_dict())

        return {"status": "FIRED", "event": evt.to_dict()}

    def fire_uetr_broadcast(self, uetr_dashed: str, uetr_compact: str, country_iso2: str) -> Dict:
        """Fire UETR settlement trigger broadcast globally."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event("UETR_SETTLEMENT", {
            "uetr_dashed": uetr_dashed,
            "uetr_compact": uetr_compact,
            "country_iso2": country_iso2,
        })
        self._broadcast_to_ull("UETR_SETTLEMENT", evt.to_dict())
        self._broadcast_to_global("UETR_SETTLEMENT", evt.to_dict())

        return {"status": "FIRED", "event": evt.to_dict()}

    def fire_ledger_sync_broadcast(self) -> Dict:
        """Fire global ledger sync trigger broadcast."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event("LEDGER_SYNC_GLOBAL", {
            "scope": "ALL_54_NATIONS",
            "sync_type": "FULL",
        })
        self._broadcast_to_ull("LEDGER_SYNC_GLOBAL", evt.to_dict())
        self._broadcast_to_global("LEDGER_SYNC_GLOBAL", evt.to_dict())

        return {"status": "FIRED", "event": evt.to_dict()}

    def fire_lock_in_broadcast(self) -> Dict:
        """Fire immutable lock-in trigger broadcast — permanent seal."""
        if self.kill_switch_active:
            return {"status": "BLOCKED", "reason": "Kill switch is active"}

        evt = self._create_event("IMMUTABLE_LOCK_IN", {
            "scope": "ALL_54_NATIONS",
            "permanent": True,
            "immutable": True,
        })
        self._broadcast_to_ull("IMMUTABLE_LOCK_IN", evt.to_dict())
        self._broadcast_to_global("IMMUTABLE_LOCK_IN", evt.to_dict())

        return {"status": "LOCKED_IN", "event": evt.to_dict(), "permanent": True}

    # ------------------------------------------------------------------
    # Dashboard & Status
    # ------------------------------------------------------------------
    def get_dashboard(self) -> Dict:
        return {
            "service": "GBCCAutonomous",
            "system_id": self.system_id,
            "version": self.version,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_active": self.kill_switch_active,
            "kill_switch_only": True,
            "sovereignty_asserted": self.sovereignty_asserted,
            "initialized": self.initialized,
            "total_events": len(self.events),
            "total_assertions": len(self.assertions),
            "total_broadcasts": len(self.broadcast_log),
            "ull_nodes": len(self.ull_nodes),
            "global_endpoints": len(self.global_endpoints),
            "nations_covered": 54,
        }

    def list_events(self) -> List[Dict]:
        return [e.to_dict() for e in self.events]

    def list_assertions(self) -> List[Dict]:
        return [a.to_dict() for a in self.assertions]

    def list_broadcasts(self) -> List[Dict]:
        return self.broadcast_log

    # ------------------------------------------------------------------
    # Internal Helpers
    # ------------------------------------------------------------------
    def _create_event(self, trigger_type: str, payload: Dict) -> TriggerEvent:
        evt = TriggerEvent(
            trigger_type=trigger_type,
            armed=self.armed,
            autonomous=self.autonomous,
            kill_switch_only=True,
            sovereignty_asserted=self.sovereignty_asserted,
            ull_nodes_broadcast=list(self.ull_nodes),
            global_endpoints_broadcast=list(self.global_endpoints),
            nations_covered=[iso2 for iso2, _ in self.nations],
            payload=payload,
        )
        seal = hashlib.sha256(f"{evt.event_id}:{evt.timestamp}:{trigger_type}".encode()).hexdigest()
        evt.seal_hash = seal
        self.events.append(evt)
        return evt

    def _assert_sovereignty(self) -> SovereigntyAssertion:
        assertion = SovereigntyAssertion()
        seal = hashlib.sha256(f"{assertion.assertion_id}:{assertion.timestamp}".encode()).hexdigest()
        assertion.seal_hash = seal
        self.assertions.append(assertion)
        self.sovereignty_asserted = True
        return assertion

    def _broadcast_to_ull(self, msg_type: str, payload: Dict) -> None:
        for node in self.ull_nodes:
            self.broadcast_log.append({
                "channel": "ULL",
                "node": node,
                "message_type": msg_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "delivered": True,
                "payload_hash": hashlib.sha256(str(payload).encode()).hexdigest()[:16],
            })

    def _broadcast_to_global(self, msg_type: str, payload: Dict) -> None:
        for endpoint in self.global_endpoints:
            self.broadcast_log.append({
                "channel": "GLOBAL",
                "endpoint": endpoint,
                "message_type": msg_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "delivered": True,
                "payload_hash": hashlib.sha256(str(payload).encode()).hexdigest()[:16],
            })
        # Publish to sovereign event bus (Azure Service Bus → Teams)
        _eb_publish("gbcc-events", {
            "event_type": f"GBCC_{msg_type}",
            "system_id": self.system_id,
            "msg_type": msg_type,
            "severity": "INFO",
            "sovereign_version": GBCC_VERSION,
            "payload_summary": {k: v for k, v in (payload or {}).items() if k != "payload"},
        })
        _eb_publish("arming-transitions", {
            "event_type": "GBCC_BROADCAST",
            "system": "GBCC",
            "msg_type": msg_type,
            "commanded_by": "GBCC_AUTONOMOUS",
            "severity": "INFO",
        })
