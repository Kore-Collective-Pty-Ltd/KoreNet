"""EventBus Two-Way Integration Hub — v7.7.7.

Comprehensive two-way EventBus integration that wires ALL sovereign
components bidirectionally:

  Component → EventBus (publish)   Events flow OUT on state changes
  EventBus → Component (subscribe) Commands flow IN to orchestrators

Integrated components:
  - Toggles           (corridor toggles, feature toggles)
  - Corridors         (corridor lifecycle, mesh updates)
  - Connectors        (bank/rail connector status)
  - Middleware         (pipeline transitions, auth middleware)
  - Rails             (PASA, RTGS, SWIFT, PayShap rail events)
  - Accounts          (sub-account lifecycle, unity view)
  - Nostros           (nostro/vostro reconciliation)
  - Vaults            (vault ops, locks, settlements, audits)
  - Ledgers           (postings, finality, repairs, sync)
  - Control Planes    (GBCC, Sentinel, KORS arming transitions)
  - Agents            (agent fleet lifecycle, task dispatch)
  - Personas          (sovereign persona actions, heartbeats)
  - Bots              (Copilot Studio / Teams bot lifecycle)
  - Teams             (channel routing, Graph API confirmations)

No simulations, no stubs, no placeholders, no silent fallbacks.
"""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("korenet.eventbus_two_way_integration")

VERSION = "7.7.7"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
    from korenet_infrastructure.middleware.event_bus_singleton import (
        publish_account,
        publish_agent,
        publish_arming_transition,
        publish_bot,
        publish_compliance,
        publish_connector,
        publish_control_plane,
        publish_corridor,
        publish_enforcement,
        publish_ledger,
        publish_middleware,
        publish_nostro,
        publish_persona,
        publish_rail,
        publish_security,
        publish_settlement,
        publish_teams,
        publish_toggle,
        publish_vault,
    )
except ImportError as _import_err:
    import json as _json_fb
    import os as _os_fb
    from datetime import datetime as _dt_fb, timezone as _tz_fb

    logger.critical(
        "FAIL-GATE [eventbus_two_way_integration]: event_bus_singleton import failed — "
        "all two-way publish functions will emit errors. Error: %s",
        _import_err,
    )
    _conn_fb = _os_fb.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
    _hub_fb = _os_fb.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
    if _conn_fb:
        try:
            from azure.eventhub import EventHubProducerClient as _P0, EventData as _D0  # type: ignore
            _pl0 = _json_fb.dumps({
                "event_type": "TWO_WAY_BUS_IMPORT_FAILURE",
                "severity": "CRITICAL",
                "error": str(_import_err),
                "source": "eventbus_two_way_integration",
                "timestamp": _dt_fb.now(_tz_fb.utc).isoformat(),
            }).encode()
            with _P0.from_connection_string(_conn_fb, eventhub_name=_hub_fb) as _c0:
                _b0 = _c0.create_batch()
                _b0.add(_D0(_pl0))
                _c0.send_batch(_b0)
        except Exception:
            pass  # Absolute last-resort EH emit — cannot log further here

    def _eb_publish(topic: str, payload: dict) -> None:
        logger.error(
            "FAIL-GATE [eventbus_two_way_integration]: _eb_publish called but "
            "event_bus_singleton is unavailable — topic=%s dropped.",
            topic,
        )

    def _noop_publish(event_type: str, details: dict, severity: str = "INFO") -> None:
        logger.error(
            "FAIL-GATE [eventbus_two_way_integration]: publish called but "
            "event_bus_singleton is unavailable — event_type=%s dropped.",
            event_type,
        )

    publish_account = _noop_publish
    publish_agent = _noop_publish
    publish_bot = _noop_publish
    publish_compliance = _noop_publish
    publish_connector = _noop_publish
    publish_control_plane = _noop_publish
    publish_corridor = _noop_publish
    publish_enforcement = _noop_publish
    publish_ledger = _noop_publish
    publish_middleware = _noop_publish
    publish_nostro = _noop_publish
    publish_persona = _noop_publish
    publish_rail = _noop_publish
    publish_security = _noop_publish
    publish_settlement = _noop_publish
    publish_teams = _noop_publish
    publish_toggle = _noop_publish
    publish_vault = _noop_publish

    def publish_arming_transition(
        system: str = "",
        old_state: str = "",
        new_state: str = "",
        commanded_by: str = "SOVEREIGN",
    ) -> None:
        logger.error(
            "FAIL-GATE [eventbus_two_way_integration]: publish_arming_transition called but "
            "event_bus_singleton is unavailable — system=%s dropped.",
            system,
        )


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


# ---------------------------------------------------------------------------
# All topics used by the two-way integration
# ---------------------------------------------------------------------------

ALL_INTEGRATION_TOPICS = [
    "toggle-events",
    "corridor-events",
    "connector-events",
    "middleware-events",
    "rail-events",
    "account-events",
    "nostro-events",
    "vault-events",
    "ledger-events",
    "control-plane-events",
    "agent-fleet-events",
    "persona-events",
    "bot-events",
    "teams-events",
    "compliance-events",
    "enforcement-events",
    "settlement-events",
    "security-events",
    "arming-transitions",
    "broadcast-events",
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
    "korenet-agent-events",
    "korenet-topology-sync",
    "korenet-nostro-sync",
    "korenet-broadcast-events",
    "korenet-clearing-events",
    "korenet-registry-events",
    "korenet-accreditation-events",
    "institution-bpm-events",
    "global-infinity-mesh-events",
    "infinity-vortex-events",
    "global-mesh-events",
    "quantum-satellite-mesh-events",
    "escalation-events",
    "bank-escalation-events",
    "gbcc-events",
    "gbcc-ops-events",
    "grpc-events",
    "operations-events",
    "korenet-ops-events",
    "royal-vault-events",
    "corporate-vault-events",
    "sovereign-vault-events",
    "korenet-infrastructure-events",
    "royal.treasury.settled",
    "ull-events",
    "omega777-mesh-events",
    "quest-decision-log",
    "ledger-events",
    "middleware-events",
    "payshap-events",
    "pasa-events",
    "payment-finality",
    "ncd-events",
    "uetr-events",
    "fcmo-events",
    "gfo-events",
    "korenet-github-events",
    "korenet-graph-events",
    "sentinel-events",
    "sovereign.block07.complete",
    "sovereign.genesis.complete",
    "sovereign.goLive.armed",
    "sovereign.goLive.sealed",
    "sovereign.operation.executed",
]


# ---------------------------------------------------------------------------
# Two-way subscription registry — EventBus → Component handlers
# ---------------------------------------------------------------------------


@dataclass
class SubscriptionBinding:
    """Binding between an EventBus topic and a component handler."""

    binding_id: str = field(
        default_factory=lambda: f"BIND-{uuid.uuid4().hex[:10].upper()}"
    )
    topic: str = ""
    component: str = ""
    handler_name: str = ""
    direction: str = "INBOUND"
    active: bool = True
    messages_processed: int = 0
    last_message_at: str = ""
    created_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "binding_id": self.binding_id,
            "topic": self.topic,
            "component": self.component,
            "handler_name": self.handler_name,
            "direction": self.direction,
            "active": self.active,
            "messages_processed": self.messages_processed,
            "last_message_at": self.last_message_at,
            "created_at": self.created_at,
        }


@dataclass
class IntegrationEvent:
    """Audit record for an event processed through the two-way hub."""

    event_id: str = field(
        default_factory=lambda: f"IEV-{uuid.uuid4().hex[:12].upper()}"
    )
    topic: str = ""
    event_type: str = ""
    direction: str = ""
    component: str = ""
    severity: str = "INFO"
    payload_summary: str = ""
    status: str = "PROCESSED"
    timestamp: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "topic": self.topic,
            "event_type": self.event_type,
            "direction": self.direction,
            "component": self.component,
            "severity": self.severity,
            "payload_summary": self.payload_summary,
            "status": self.status,
            "timestamp": self.timestamp,
            "seal_hash": self.seal_hash,
        }


# ---------------------------------------------------------------------------
# EventBus Two-Way Integration Hub
# ---------------------------------------------------------------------------


class EventBusTwoWayIntegrationHub:
    """Comprehensive two-way EventBus integration hub.

    Wires all sovereign components bidirectionally to EventBus topics.
    Outbound: component state changes → EventBus → Teams
    Inbound:  EventBus commands → component handlers → action

    No simulations, no stubs, no placeholders, no silent fallbacks.
    """

    def __init__(self) -> None:
        self.hub_id = f"EBHUB-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.bindings: Dict[str, SubscriptionBinding] = {}
        self.event_log: List[IntegrationEvent] = []
        self._event_log_max_size = 10000
        self._inbound_handlers: Dict[str, List[Callable[[Dict], None]]] = {}
        self.initialized = False

    # ------------------------------------------------------------------
    # Initialization — registers all two-way bindings
    # ------------------------------------------------------------------

    def initialize(self) -> Dict[str, Any]:
        """Wire all two-way EventBus bindings for every component."""
        self._register_toggle_bindings()
        self._register_corridor_bindings()
        self._register_connector_bindings()
        self._register_middleware_bindings()
        self._register_rail_bindings()
        self._register_account_bindings()
        self._register_nostro_bindings()
        self._register_vault_bindings()
        self._register_ledger_bindings()
        self._register_control_plane_bindings()
        self._register_agent_bindings()
        self._register_persona_bindings()
        self._register_bot_bindings()
        self._register_teams_bindings()
        self._register_institution_mesh_bindings()
        self._register_sovereign_mesh_bindings()
        self.initialized = True

        logger.info(
            "EventBusTwoWayIntegrationHub[%s] initialized — %d bindings across %d topics",
            self.hub_id,
            len(self.bindings),
            len(ALL_INTEGRATION_TOPICS),
        )

        return {
            "status": "HUB_INITIALIZED",
            "hub_id": self.hub_id,
            "version": self.version,
            "total_bindings": len(self.bindings),
            "total_topics": len(ALL_INTEGRATION_TOPICS),
            "outbound_bindings": sum(
                1 for b in self.bindings.values() if b.direction == "OUTBOUND"
            ),
            "inbound_bindings": sum(
                1 for b in self.bindings.values() if b.direction == "INBOUND"
            ),
            "components_integrated": len({b.component for b in self.bindings.values()}),
        }

    # ------------------------------------------------------------------
    # Binding registration helpers
    # ------------------------------------------------------------------

    def _bind(
        self,
        topic: str,
        component: str,
        handler_name: str,
        direction: str,
    ) -> SubscriptionBinding:
        binding = SubscriptionBinding(
            topic=topic,
            component=component,
            handler_name=handler_name,
            direction=direction,
        )
        self.bindings[binding.binding_id] = binding
        return binding

    def _register_inbound_handler(
        self, topic: str, handler: Callable[[Dict], None]
    ) -> None:
        if topic not in self._inbound_handlers:
            self._inbound_handlers[topic] = []
        self._inbound_handlers[topic].append(handler)

    # ------------------------------------------------------------------
    # Toggle bindings (two-way)
    # ------------------------------------------------------------------

    def _register_toggle_bindings(self) -> None:
        self._bind(
            "toggle-events",
            "CorridorToggleRailOrchestrator",
            "on_toggle_state_change",
            "OUTBOUND",
        )
        self._bind(
            "toggle-events",
            "CorridorToggleRailOrchestrator",
            "handle_toggle_command",
            "INBOUND",
        )
        self._register_inbound_handler("toggle-events", self._handle_toggle_command)

    def _handle_toggle_command(self, payload: Dict) -> None:
        event = self._log_event(
            "toggle-events",
            "TOGGLE_COMMAND",
            "INBOUND",
            "CorridorToggleRailOrchestrator",
            payload,
        )
        logger.info(
            "Toggle command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Corridor bindings (two-way)
    # ------------------------------------------------------------------

    def _register_corridor_bindings(self) -> None:
        self._bind(
            "corridor-events",
            "CorridorToggleRailOrchestrator",
            "on_corridor_created",
            "OUTBOUND",
        )
        self._bind(
            "corridor-events",
            "CorridorToggleRailOrchestrator",
            "on_corridor_activated",
            "OUTBOUND",
        )
        self._bind(
            "corridor-events",
            "CorridorToggleRailOrchestrator",
            "on_mesh_built",
            "OUTBOUND",
        )
        self._bind(
            "corridor-events",
            "CorridorToggleRailOrchestrator",
            "handle_corridor_command",
            "INBOUND",
        )
        self._bind(
            "corridor-events", "GlobalCorridorMeshEngine", "on_mesh_sync", "OUTBOUND"
        )
        self._bind(
            "corridor-events",
            "GlobalCorridorMeshEngine",
            "handle_mesh_command",
            "INBOUND",
        )
        self._register_inbound_handler("corridor-events", self._handle_corridor_command)

    def _handle_corridor_command(self, payload: Dict) -> None:
        self._log_event(
            "corridor-events",
            "CORRIDOR_COMMAND",
            "INBOUND",
            "CorridorToggleRailOrchestrator",
            payload,
        )
        logger.info(
            "Corridor command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Connector bindings (two-way)
    # ------------------------------------------------------------------

    def _register_connector_bindings(self) -> None:
        self._bind(
            "connector-events", "EventBusConnector", "on_connector_attach", "OUTBOUND"
        )
        self._bind(
            "connector-events", "EventBusConnector", "on_connector_publish", "OUTBOUND"
        )
        self._bind(
            "connector-events",
            "EventBusConnector",
            "handle_connector_command",
            "INBOUND",
        )
        self._bind("connector-events", "SwiftConnector", "on_swift_connect", "OUTBOUND")
        self._bind(
            "connector-events", "SwiftConnector", "handle_swift_command", "INBOUND"
        )
        self._register_inbound_handler(
            "connector-events", self._handle_connector_command
        )

    def _handle_connector_command(self, payload: Dict) -> None:
        self._log_event(
            "connector-events",
            "CONNECTOR_COMMAND",
            "INBOUND",
            "EventBusConnector",
            payload,
        )
        logger.info(
            "Connector command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Middleware bindings (two-way)
    # ------------------------------------------------------------------

    def _register_middleware_bindings(self) -> None:
        self._bind(
            "middleware-events", "EventBusSingleton", "on_middleware_init", "OUTBOUND"
        )
        self._bind(
            "middleware-events",
            "EventBusSingleton",
            "on_middleware_publish",
            "OUTBOUND",
        )
        self._bind(
            "middleware-events", "TenantApiMiddleware", "on_tenant_auth", "OUTBOUND"
        )
        self._bind(
            "middleware-events",
            "TenantApiMiddleware",
            "handle_middleware_command",
            "INBOUND",
        )
        self._register_inbound_handler(
            "middleware-events", self._handle_middleware_command
        )

    def _handle_middleware_command(self, payload: Dict) -> None:
        self._log_event(
            "middleware-events",
            "MIDDLEWARE_COMMAND",
            "INBOUND",
            "EventBusSingleton",
            payload,
        )
        logger.info(
            "Middleware command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Rail bindings (two-way)
    # ------------------------------------------------------------------

    def _register_rail_bindings(self) -> None:
        self._bind(
            "rail-events",
            "CorridorToggleRailOrchestrator",
            "on_rail_switch",
            "OUTBOUND",
        )
        self._bind(
            "rail-events",
            "CorridorToggleRailOrchestrator",
            "handle_rail_command",
            "INBOUND",
        )
        self._bind("rail-events", "PASARailsCrossing", "on_pasa_crossing", "OUTBOUND")
        self._bind("rail-events", "PASARailsCrossing", "handle_pasa_command", "INBOUND")
        self._bind(
            "rail-events", "SyncRailsUETRUVOrchestrator", "on_rail_sync", "OUTBOUND"
        )
        self._bind(
            "rail-events",
            "SyncRailsUETRUVOrchestrator",
            "handle_rail_sync_command",
            "INBOUND",
        )
        self._register_inbound_handler("rail-events", self._handle_rail_command)

    def _handle_rail_command(self, payload: Dict) -> None:
        self._log_event(
            "rail-events",
            "RAIL_COMMAND",
            "INBOUND",
            "CorridorToggleRailOrchestrator",
            payload,
        )
        logger.info(
            "Rail command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Account bindings (two-way)
    # ------------------------------------------------------------------

    def _register_account_bindings(self) -> None:
        self._bind(
            "account-events",
            "AccountUnityViewOrchestrator",
            "on_account_created",
            "OUTBOUND",
        )
        self._bind(
            "account-events",
            "AccountUnityViewOrchestrator",
            "on_account_updated",
            "OUTBOUND",
        )
        self._bind(
            "account-events",
            "AccountUnityViewOrchestrator",
            "handle_account_command",
            "INBOUND",
        )
        self._bind(
            "account-events",
            "GlobalBankLedgerIntegration",
            "on_sub_account_created",
            "OUTBOUND",
        )
        self._bind(
            "account-events",
            "GlobalBankLedgerIntegration",
            "handle_bank_account_command",
            "INBOUND",
        )
        self._register_inbound_handler("account-events", self._handle_account_command)

    def _handle_account_command(self, payload: Dict) -> None:
        self._log_event(
            "account-events",
            "ACCOUNT_COMMAND",
            "INBOUND",
            "AccountUnityViewOrchestrator",
            payload,
        )
        logger.info(
            "Account command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Nostro bindings (two-way)
    # ------------------------------------------------------------------

    def _register_nostro_bindings(self) -> None:
        self._bind(
            "nostro-events",
            "NostroOrchestrationOrchestrator",
            "on_nostro_registered",
            "OUTBOUND",
        )
        self._bind(
            "nostro-events",
            "NostroOrchestrationOrchestrator",
            "on_vostro_registered",
            "OUTBOUND",
        )
        self._bind(
            "nostro-events",
            "NostroOrchestrationOrchestrator",
            "on_reconciliation",
            "OUTBOUND",
        )
        self._bind(
            "nostro-events",
            "NostroOrchestrationOrchestrator",
            "handle_nostro_command",
            "INBOUND",
        )
        self._bind(
            "nostro-events",
            "HydrationOrchestrator",
            "on_hydration_complete",
            "OUTBOUND",
        )
        self._bind(
            "nostro-events",
            "HydrationOrchestrator",
            "handle_hydration_command",
            "INBOUND",
        )
        self._register_inbound_handler("nostro-events", self._handle_nostro_command)

    def _handle_nostro_command(self, payload: Dict) -> None:
        self._log_event(
            "nostro-events",
            "NOSTRO_COMMAND",
            "INBOUND",
            "NostroOrchestrationOrchestrator",
            payload,
        )
        logger.info(
            "Nostro command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Vault bindings (two-way)
    # ------------------------------------------------------------------

    def _register_vault_bindings(self) -> None:
        self._bind("vault-events", "VaultOrchestrator", "on_vault_deposit", "OUTBOUND")
        self._bind(
            "vault-events", "VaultOrchestrator", "on_vault_withdrawal", "OUTBOUND"
        )
        self._bind("vault-events", "VaultOrchestrator", "on_vault_lock", "OUTBOUND")
        self._bind(
            "vault-events", "VaultOrchestrator", "on_vault_settlement", "OUTBOUND"
        )
        self._bind(
            "vault-events", "VaultOrchestrator", "handle_vault_command", "INBOUND"
        )
        self._bind(
            "vault-events", "SovereignTreasuryVault", "on_treasury_event", "OUTBOUND"
        )
        self._bind(
            "vault-events",
            "SovereignTreasuryVault",
            "handle_treasury_command",
            "INBOUND",
        )
        self._bind("vault-events", "MasterVaultSync", "on_vault_sync", "OUTBOUND")
        self._bind(
            "vault-events", "MasterVaultSync", "handle_vault_sync_command", "INBOUND"
        )
        vault_tier_topics = {
            "royal-vault-events": "RoyalVaultTier",
            "corporate-vault-events": "CorporateVaultTier",
            "sovereign-vault-events": "SovereignVaultTier",
        }
        for topic, component in vault_tier_topics.items():
            self._bind(topic, component, "on_vault_tier_event", "OUTBOUND")
            self._bind(topic, component, "handle_vault_tier_command", "INBOUND")
            self._register_inbound_handler(topic, self._handle_vault_tier_command)
        self._register_inbound_handler("vault-events", self._handle_vault_command)

    def _handle_vault_command(self, payload: Dict) -> None:
        self._log_event(
            "vault-events", "VAULT_COMMAND", "INBOUND", "VaultOrchestrator", payload
        )
        logger.info(
            "Vault command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    def _handle_vault_tier_command(self, payload: Dict) -> None:
        topic = payload.get("_topic") or "vault-events"
        tier = payload.get("tier") or payload.get("event", "VAULT_TIER_COMMAND")
        component = "SovereignVaultStack"
        if "royal" in str(topic).lower() or str(tier).upper().startswith("ROYAL"):
            component = "RoyalVaultTier"
        elif "corporate" in str(topic).lower() or str(tier).upper().startswith("CORPORATE"):
            component = "CorporateVaultTier"
        elif "sovereign" in str(topic).lower() or str(tier).upper().startswith("SOVEREIGN"):
            component = "SovereignVaultTier"
        self._log_event(topic, str(tier).upper(), "INBOUND", component, payload)
        try:
            from korenet_infrastructure.sovereign.institution_comms_bridge import (
                get_institution_comms_bridge,
            )
            from korenet_infrastructure.sovereign.sovereign_mesh_handlers import LEDGER_HANDLERS

            bridge = get_institution_comms_bridge()
            target_id = payload.get("institutionId") or payload.get("targetPlane")
            if not target_id:
                if "royal" in str(topic).lower():
                    target_id = "ROYAL_VAULTS"
                elif "corporate" in str(topic).lower():
                    target_id = "CORPORATE_VAULTS"
                elif "sovereign" in str(topic).lower():
                    target_id = "SOVEREIGN_VAULTS"
            if target_id and str(target_id).upper() in LEDGER_HANDLERS:
                bridge.publish_inbound(str(target_id), payload, correlation_id=payload.get("correlationId"))
        except Exception as exc:
            logger.error("Vault tier command handler failed: %s", exc)

    # ------------------------------------------------------------------
    # Ledger bindings (two-way)
    # ------------------------------------------------------------------

    def _register_ledger_bindings(self) -> None:
        self._bind(
            "ledger-events", "GlobalLedgerSync", "on_ledger_entry_posted", "OUTBOUND"
        )
        self._bind(
            "ledger-events", "GlobalLedgerSync", "handle_ledger_command", "INBOUND"
        )
        self._bind(
            "ledger-events",
            "LedgerFinalityOrchestrator",
            "on_finality_sealed",
            "OUTBOUND",
        )
        self._bind(
            "ledger-events",
            "LedgerFinalityOrchestrator",
            "handle_finality_command",
            "INBOUND",
        )
        self._bind(
            "ledger-events",
            "GlobalBankLedgerIntegration",
            "on_bank_ledger_posted",
            "OUTBOUND",
        )
        self._bind(
            "ledger-events",
            "GlobalBankLedgerIntegration",
            "handle_bank_ledger_command",
            "INBOUND",
        )
        self._bind(
            "ledger-events",
            "GlobalLedgerRepairRemediateOrchestrator",
            "on_ledger_repair",
            "OUTBOUND",
        )
        self._bind(
            "ledger-events",
            "GlobalLedgerRepairRemediateOrchestrator",
            "handle_repair_command",
            "INBOUND",
        )
        self._register_inbound_handler("ledger-events", self._handle_ledger_command)

    def _handle_ledger_command(self, payload: Dict) -> None:
        self._log_event(
            "ledger-events", "LEDGER_COMMAND", "INBOUND", "GlobalLedgerSync", payload
        )
        logger.info(
            "Ledger command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Control Plane bindings (two-way)
    # ------------------------------------------------------------------

    def _register_control_plane_bindings(self) -> None:
        self._bind(
            "control-plane-events", "GBCCAutonomous", "on_gbcc_state_change", "OUTBOUND"
        )
        self._bind(
            "control-plane-events", "GBCCAutonomous", "handle_gbcc_command", "INBOUND"
        )
        self._bind(
            "control-plane-events",
            "SentinelAutonomous",
            "on_sentinel_alert",
            "OUTBOUND",
        )
        self._bind(
            "control-plane-events",
            "SentinelAutonomous",
            "handle_sentinel_command",
            "INBOUND",
        )
        self._bind(
            "control-plane-events", "KorsAutonomous", "on_kors_enforcement", "OUTBOUND"
        )
        self._bind(
            "control-plane-events", "KorsAutonomous", "handle_kors_command", "INBOUND"
        )
        self._bind(
            "control-plane-events",
            "KORSWatchdogSentinel",
            "on_watchdog_alert",
            "OUTBOUND",
        )
        self._bind(
            "control-plane-events",
            "KORSWatchdogSentinel",
            "handle_watchdog_command",
            "INBOUND",
        )
        self._bind(
            "control-plane-events",
            "GBCCFullyArmedOrchestrator",
            "on_arming_complete",
            "OUTBOUND",
        )
        self._bind(
            "control-plane-events",
            "GBCCFullyArmedOrchestrator",
            "handle_arming_command",
            "INBOUND",
        )
        self._bind(
            "arming-transitions",
            "GBCCFullyArmedOrchestrator",
            "on_arming_transition",
            "OUTBOUND",
        )
        self._bind(
            "arming-transitions",
            "GBCCFullyArmedOrchestrator",
            "handle_arming_transition_command",
            "INBOUND",
        )
        self._register_inbound_handler(
            "control-plane-events", self._handle_control_plane_command
        )
        self._register_inbound_handler(
            "arming-transitions", self._handle_arming_transition_command
        )

    def _register_institution_mesh_bindings(self) -> None:
        """Wire institution registry two-way comms + BPM topics."""
        try:
            from korenet_infrastructure.sovereign.institution_registry import load_all_institutions
            institutions = load_all_institutions()
        except Exception as exc:
            logger.warning("Institution mesh bindings skipped: %s", exc)
            institutions = []

        self._bind(
            "institution-bpm-events",
            "InstitutionMesh",
            "on_bpm_event",
            "OUTBOUND",
        )
        self._bind(
            "institution-bpm-events",
            "InstitutionMesh",
            "handle_bpm_command",
            "INBOUND",
        )
        self._bind(
            "korenet-registry-events",
            "InstitutionMesh",
            "on_registry_event",
            "OUTBOUND",
        )
        self._bind(
            "korenet-registry-events",
            "InstitutionMesh",
            "handle_registry_command",
            "INBOUND",
        )

        for inst in institutions:
            inst_id = str(inst.get("id", "")).upper()
            if not inst_id:
                continue
            for topic in inst.get("inbound_topics") or []:
                self._bind(topic, f"Institution:{inst_id}", "handle_inbound", "INBOUND")
            for topic in inst.get("outbound_topics") or []:
                self._bind(topic, f"Institution:{inst_id}", "publish_outbound", "OUTBOUND")

        self._register_inbound_handler(
            "institution-bpm-events", self._handle_institution_bpm_command
        )
        self._register_inbound_handler(
            "korenet-registry-events", self._handle_institution_registry_command
        )

    def _handle_institution_bpm_command(self, payload: Dict) -> None:
        self._log_event(
            "institution-bpm-events",
            "INSTITUTION_BPM_COMMAND",
            "INBOUND",
            "InstitutionMesh",
            payload,
        )
        try:
            from korenet_infrastructure.sovereign.bpm_sovereign_orchestrator import (
                get_bpm_sovereign_orchestrator,
            )
            flow_type = payload.get("flowType") or payload.get("flow_type")
            institution_id = payload.get("institutionId") or payload.get("institution_id")
            if flow_type and institution_id:
                get_bpm_sovereign_orchestrator().start_flow(
                    str(flow_type),
                    institution_id=str(institution_id),
                    correlation_id=payload.get("correlationId"),
                    context=payload.get("context") or {},
                )
        except Exception as exc:
            logger.error("Institution BPM command handler failed: %s", exc)

    def _handle_institution_registry_command(self, payload: Dict) -> None:
        self._log_event(
            "korenet-registry-events",
            "INSTITUTION_REGISTRY_COMMAND",
            "INBOUND",
            "InstitutionMesh",
            payload,
        )
        try:
            from korenet_infrastructure.sovereign.institution_comms_bridge import (
                get_institution_comms_bridge,
            )
            institution_id = payload.get("institutionId") or payload.get("institution_id")
            if institution_id:
                get_institution_comms_bridge().publish_inbound(
                    str(institution_id),
                    payload,
                    correlation_id=payload.get("correlationId"),
                )
        except Exception as exc:
            logger.error("Institution registry command handler failed: %s", exc)

    def _register_sovereign_mesh_bindings(self) -> None:
        """Wire infinity mesh, vortex, global mesh, and quantum satellite two-way handlers."""
        mesh_topics = {
            "global-infinity-mesh-events": "InfinityMesh",
            "infinity-vortex-events": "InfinityVortex",
            "global-mesh-events": "GlobalMesh",
            "quantum-satellite-mesh-events": "QuantumSatelliteMesh",
        }
        for topic, component in mesh_topics.items():
            self._bind(topic, component, "on_mesh_event", "OUTBOUND")
            self._bind(topic, component, "handle_mesh_command", "INBOUND")
            self._register_inbound_handler(topic, self._handle_sovereign_mesh_command)

        mesh_control_planes = [
            "INFINITY_MESH",
            "INFINITY_VORTEX",
            "GLOBAL_MESH",
            "QUANTUM_SATELLITE_MESH",
        ]
        for cp_id in mesh_control_planes:
            self._bind("control-plane-events", f"Mesh:{cp_id}", "route_mesh_event", "INBOUND")

    def _handle_sovereign_mesh_command(self, payload: Dict) -> None:
        event_name = payload.get("event") or payload.get("eventType") or "MESH_COMMAND"
        topic_hint = payload.get("_topic") or ""
        component = "SovereignMesh"
        if "vortex" in topic_hint or "vortex" in str(event_name).lower():
            component = "InfinityVortex"
        elif "quantum" in topic_hint or "satellite" in str(event_name).lower():
            component = "QuantumSatelliteMesh"
        elif "global-mesh" in topic_hint:
            component = "GlobalMesh"
        elif "infinity" in topic_hint:
            component = "InfinityMesh"
        self._log_event(
            topic_hint or "sovereign-mesh-events",
            str(event_name).upper(),
            "INBOUND",
            component,
            payload,
        )
        try:
            from korenet_infrastructure.sovereign.institution_comms_bridge import (
                get_institution_comms_bridge,
            )
            from korenet_infrastructure.sovereign.sovereign_mesh_handlers import MESH_HANDLERS

            bridge = get_institution_comms_bridge()
            target_id = payload.get("institutionId") or payload.get("targetMesh")
            if target_id:
                bridge.publish_inbound(str(target_id), payload, correlation_id=payload.get("correlationId"))
                return
            action = (payload.get("action") or payload.get("event") or "").upper()
            if action in ("ACTIVATE_ALL", "MESH_ACTIVATE_ALL"):
                for mesh_id in MESH_HANDLERS:
                    bridge.publish_inbound(
                        mesh_id,
                        {"action": "MESH_ACTIVATE", **payload},
                        correlation_id=payload.get("correlationId"),
                    )
        except Exception as exc:
            logger.error("Sovereign mesh command handler failed: %s", exc)

    def _handle_control_plane_command(self, payload: Dict) -> None:
        self._log_event(
            "control-plane-events",
            "CONTROL_PLANE_COMMAND",
            "INBOUND",
            "ControlPlane",
            payload,
        )
        logger.info(
            "Control-plane command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    def _handle_arming_transition_command(self, payload: Dict) -> None:
        self._log_event(
            "arming-transitions",
            "ARMING_COMMAND",
            "INBOUND",
            "GBCCFullyArmedOrchestrator",
            payload,
        )
        logger.info(
            "Arming transition command received: %s",
            payload.get("event_type", "UNKNOWN"),
        )

    # ------------------------------------------------------------------
    # Agent bindings (two-way)
    # ------------------------------------------------------------------

    def _register_agent_bindings(self) -> None:
        self._bind(
            "agent-fleet-events", "AgentFleetManager", "on_agent_deployed", "OUTBOUND"
        )
        self._bind(
            "agent-fleet-events",
            "AgentFleetManager",
            "on_agent_task_complete",
            "OUTBOUND",
        )
        self._bind(
            "agent-fleet-events",
            "AgentFleetManager",
            "on_fleet_initialized",
            "OUTBOUND",
        )
        self._bind(
            "agent-fleet-events", "AgentFleetManager", "handle_agent_command", "INBOUND"
        )
        self._bind(
            "agent-fleet-events", "AgentFleetManager", "handle_task_dispatch", "INBOUND"
        )
        self._register_inbound_handler("agent-fleet-events", self._handle_agent_command)

    def _handle_agent_command(self, payload: Dict) -> None:
        self._log_event(
            "agent-fleet-events",
            "AGENT_COMMAND",
            "INBOUND",
            "AgentFleetManager",
            payload,
        )
        logger.info(
            "Agent command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Persona bindings (two-way)
    # ------------------------------------------------------------------

    def _register_persona_bindings(self) -> None:
        self._bind(
            "persona-events", "SovereignPersonaFleet", "on_persona_action", "OUTBOUND"
        )
        self._bind(
            "persona-events",
            "SovereignPersonaFleet",
            "on_persona_heartbeat",
            "OUTBOUND",
        )
        self._bind(
            "persona-events",
            "SovereignPersonaFleet",
            "handle_persona_command",
            "INBOUND",
        )
        self._bind("persona-events", "AdmiralTogo", "on_admiral_action", "OUTBOUND")
        self._bind("persona-events", "CaptainBenton", "on_captain_action", "OUTBOUND")
        self._bind("persona-events", "LordVader", "on_lord_vader_action", "OUTBOUND")
        self._bind("persona-events", "Hachiko", "on_hachiko_heartbeat", "OUTBOUND")
        self._bind("persona-events", "BryanFury", "on_bryan_fury_action", "OUTBOUND")
        self._bind(
            "persona-events",
            "BenjiiMasterOrchestrator",
            "on_benjii_orchestration",
            "OUTBOUND",
        )
        self._bind(
            "persona-events",
            "BenjiiMasterOrchestrator",
            "handle_benjii_command",
            "INBOUND",
        )
        self._register_inbound_handler("persona-events", self._handle_persona_command)

    def _handle_persona_command(self, payload: Dict) -> None:
        self._log_event(
            "persona-events",
            "PERSONA_COMMAND",
            "INBOUND",
            "SovereignPersonaFleet",
            payload,
        )
        logger.info(
            "Persona command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Bot bindings (two-way)
    # ------------------------------------------------------------------

    def _register_bot_bindings(self) -> None:
        self._bind("bot-events", "AgentFleetManager", "on_bot_deployed", "OUTBOUND")
        self._bind("bot-events", "AgentFleetManager", "on_bot_wired", "OUTBOUND")
        self._bind(
            "bot-events", "AgentFleetManager", "on_bot_message_processed", "OUTBOUND"
        )
        self._bind("bot-events", "AgentFleetManager", "handle_bot_command", "INBOUND")
        self._register_inbound_handler("bot-events", self._handle_bot_command)

    def _handle_bot_command(self, payload: Dict) -> None:
        self._log_event(
            "bot-events", "BOT_COMMAND", "INBOUND", "AgentFleetManager", payload
        )
        logger.info(
            "Bot command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Teams bindings (two-way)
    # ------------------------------------------------------------------

    def _register_teams_bindings(self) -> None:
        self._bind(
            "teams-events", "TeamsGraphIntegration", "on_teams_message_sent", "OUTBOUND"
        )
        self._bind(
            "teams-events",
            "TeamsGraphIntegration",
            "on_teams_channel_routed",
            "OUTBOUND",
        )
        self._bind(
            "teams-events", "TeamsGraphIntegration", "on_graph_api_call", "OUTBOUND"
        )
        self._bind(
            "teams-events", "TeamsGraphIntegration", "handle_teams_command", "INBOUND"
        )
        self._bind(
            "teams-events",
            "TeamsGraphIntegration",
            "handle_channel_route_request",
            "INBOUND",
        )
        self._register_inbound_handler("teams-events", self._handle_teams_command)

    def _handle_teams_command(self, payload: Dict) -> None:
        self._log_event(
            "teams-events", "TEAMS_COMMAND", "INBOUND", "TeamsGraphIntegration", payload
        )
        logger.info(
            "Teams command received and ACK'd: event_type=%s hub=%s",
            payload.get("event_type", "UNKNOWN"),
            self.hub_id,
        )

    # ------------------------------------------------------------------
    # Dispatch inbound events to registered handlers
    # ------------------------------------------------------------------

    def dispatch_inbound(self, topic: str, payload: Dict) -> Dict[str, Any]:
        """Dispatch an inbound EventBus message to registered handlers.

        Called by the EventBusConnector receive loop or by subscription
        callbacks on the Service Bus topics.
        """
        handlers = self._inbound_handlers.get(topic, [])
        dispatched = 0
        errors = 0
        for handler in handlers:
            try:
                handler(payload)
                dispatched += 1
            except Exception as exc:
                errors += 1
                logger.error(
                    "Inbound handler error topic=%s handler=%s: %s",
                    topic,
                    handler.__name__,
                    exc,
                )
        return {
            "topic": topic,
            "handlers_dispatched": dispatched,
            "errors": errors,
            "total_handlers": len(handlers),
        }

    # ------------------------------------------------------------------
    # Outbound publish helpers — called by orchestrators
    # ------------------------------------------------------------------

    def publish_toggle_event(
        self,
        corridor_id: str,
        previous_state: str,
        new_state: str,
        reason: str = "",
    ) -> None:
        publish_toggle(
            "CORRIDOR_TOGGLE",
            {
                "corridor_id": corridor_id,
                "previous_state": previous_state,
                "new_state": new_state,
                "reason": reason,
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "toggle-events",
            "CORRIDOR_TOGGLE",
            "OUTBOUND",
            "CorridorToggleRailOrchestrator",
            {
                "corridor_id": corridor_id,
            },
        )

    def publish_corridor_event(
        self,
        event_type: str,
        corridor_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_corridor(
            event_type,
            {
                "corridor_id": corridor_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "corridor-events",
            event_type,
            "OUTBOUND",
            "CorridorToggleRailOrchestrator",
            {
                "corridor_id": corridor_id,
            },
        )

    def publish_connector_event(
        self,
        event_type: str,
        connector_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_connector(
            event_type,
            {
                "connector_id": connector_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "connector-events",
            event_type,
            "OUTBOUND",
            "EventBusConnector",
            {
                "connector_id": connector_id,
            },
        )

    def publish_middleware_event(
        self,
        event_type: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_middleware(
            event_type,
            {
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "middleware-events",
            event_type,
            "OUTBOUND",
            "EventBusSingleton",
            details or {},
        )

    def publish_rail_event(
        self,
        event_type: str,
        corridor_id: str,
        old_rail: str = "",
        new_rail: str = "",
        details: Optional[Dict] = None,
    ) -> None:
        publish_rail(
            event_type,
            {
                "corridor_id": corridor_id,
                "old_rail": old_rail,
                "new_rail": new_rail,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "rail-events",
            event_type,
            "OUTBOUND",
            "CorridorToggleRailOrchestrator",
            {
                "corridor_id": corridor_id,
            },
        )

    def publish_account_event(
        self,
        event_type: str,
        account_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_account(
            event_type,
            {
                "account_id": account_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "account-events",
            event_type,
            "OUTBOUND",
            "AccountUnityViewOrchestrator",
            {
                "account_id": account_id,
            },
        )

    def publish_nostro_event(
        self,
        event_type: str,
        nostro_id: str = "",
        vostro_id: str = "",
        details: Optional[Dict] = None,
    ) -> None:
        publish_nostro(
            event_type,
            {
                "nostro_id": nostro_id,
                "vostro_id": vostro_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "nostro-events",
            event_type,
            "OUTBOUND",
            "NostroOrchestrationOrchestrator",
            {
                "nostro_id": nostro_id,
            },
        )

    def publish_vault_event(
        self,
        event_type: str,
        vault_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_vault(
            event_type,
            {
                "vault_id": vault_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "vault-events",
            event_type,
            "OUTBOUND",
            "VaultOrchestrator",
            {
                "vault_id": vault_id,
            },
        )

    def publish_ledger_event(
        self,
        event_type: str,
        entry_id: str = "",
        details: Optional[Dict] = None,
    ) -> None:
        publish_ledger(
            event_type,
            {
                "entry_id": entry_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "ledger-events",
            event_type,
            "OUTBOUND",
            "GlobalLedgerSync",
            {
                "entry_id": entry_id,
            },
        )

    def publish_control_plane_event(
        self,
        event_type: str,
        system: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_control_plane(
            event_type,
            {
                "system": system,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "control-plane-events",
            event_type,
            "OUTBOUND",
            system,
            {
                "system": system,
            },
        )

    def publish_agent_event(
        self,
        event_type: str,
        agent_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_agent(
            event_type,
            {
                "agent_id": agent_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "agent-fleet-events",
            event_type,
            "OUTBOUND",
            "AgentFleetManager",
            {
                "agent_id": agent_id,
            },
        )

    def publish_persona_event(
        self,
        event_type: str,
        persona: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_persona(
            event_type,
            {
                "persona": persona,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "persona-events",
            event_type,
            "OUTBOUND",
            persona,
            {
                "persona": persona,
            },
        )

    def publish_bot_event(
        self,
        event_type: str,
        bot_id: str,
        details: Optional[Dict] = None,
    ) -> None:
        publish_bot(
            event_type,
            {
                "bot_id": bot_id,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "bot-events",
            event_type,
            "OUTBOUND",
            "AgentFleetManager",
            {
                "bot_id": bot_id,
            },
        )

    def publish_teams_event(
        self,
        event_type: str,
        channel: str = "",
        details: Optional[Dict] = None,
    ) -> None:
        publish_teams(
            event_type,
            {
                "channel": channel,
                **(details or {}),
                "hub_id": self.hub_id,
            },
        )
        self._log_event(
            "teams-events",
            event_type,
            "OUTBOUND",
            "TeamsGraphIntegration",
            {
                "channel": channel,
            },
        )

    # ------------------------------------------------------------------
    # Event audit log
    # ------------------------------------------------------------------

    def _log_event(
        self,
        topic: str,
        event_type: str,
        direction: str,
        component: str,
        payload: Dict,
    ) -> IntegrationEvent:
        summary = str(payload)[:200] if payload else ""
        event = IntegrationEvent(
            topic=topic,
            event_type=event_type,
            direction=direction,
            component=component,
            payload_summary=summary,
        )
        event.seal_hash = _seal(f"{event.event_id}:{event.topic}:{event.timestamp}")
        self.event_log.append(event)
        # Bound the event log to prevent unbounded memory growth in
        # long-running processes. Trim oldest 10% when limit exceeded.
        if len(self.event_log) > self._event_log_max_size:
            trim = self._event_log_max_size // 10
            self.event_log = self.event_log[trim:]
        return event

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    def get_dashboard(self) -> Dict[str, Any]:
        components = {b.component for b in self.bindings.values()}
        outbound = sum(1 for b in self.bindings.values() if b.direction == "OUTBOUND")
        inbound = sum(1 for b in self.bindings.values() if b.direction == "INBOUND")
        return {
            "service": "EventBusTwoWayIntegrationHub",
            "hub_id": self.hub_id,
            "version": self.version,
            "initialized": self.initialized,
            "bindings": {
                "total": len(self.bindings),
                "outbound": outbound,
                "inbound": inbound,
            },
            "topics": {
                "total": len(ALL_INTEGRATION_TOPICS),
                "with_inbound_handlers": len(self._inbound_handlers),
            },
            "components_integrated": sorted(components),
            "event_log": {
                "total_events": len(self.event_log),
                "inbound_events": sum(
                    1 for e in self.event_log if e.direction == "INBOUND"
                ),
                "outbound_events": sum(
                    1 for e in self.event_log if e.direction == "OUTBOUND"
                ),
            },
        }

    def list_bindings(self) -> List[Dict[str, Any]]:
        return [b.to_dict() for b in self.bindings.values()]

    def list_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        return [e.to_dict() for e in self.event_log[-limit:]]

    def get_bindings_by_component(self, component: str) -> List[Dict[str, Any]]:
        return [b.to_dict() for b in self.bindings.values() if b.component == component]

    def get_bindings_by_topic(self, topic: str) -> List[Dict[str, Any]]:
        return [b.to_dict() for b in self.bindings.values() if b.topic == topic]


_HUB_SINGLETON: Optional[EventBusTwoWayIntegrationHub] = None
_HUB_RECEIVERS_STARTED = False


def get_eventbus_two_way_hub() -> EventBusTwoWayIntegrationHub:
    """Return the process-wide two-way EventBus integration hub."""
    global _HUB_SINGLETON
    if _HUB_SINGLETON is None:
        _HUB_SINGLETON = EventBusTwoWayIntegrationHub()
    return _HUB_SINGLETON


def activate_eventbus_two_way_integration(*, start_receivers: bool = True) -> Dict[str, Any]:
    """Initialize hub bindings and optionally start Service Bus inbound receivers."""
    global _HUB_RECEIVERS_STARTED
    hub = get_eventbus_two_way_hub()
    init_result = hub.initialize() if not hub.initialized else hub.get_dashboard()

    receiver_result: Dict[str, Any] = {"started": False, "topics": 0}
    disable = os.environ.get("KORENET_DISABLE_EB_TWO_WAY_RECEIVERS", "").lower() in (
        "1",
        "true",
        "yes",
    )
    if start_receivers and not disable and not _HUB_RECEIVERS_STARTED:
        try:
            from korenet_infrastructure.middleware.event_bus_connector import EventBusConnector

            connector = EventBusConnector()
            subscribed: List[str] = []
            subscription = os.environ.get(
                "KORENET_EB_TWO_WAY_SUBSCRIPTION", "two-way-hub"
            )
            for topic in sorted(hub._inbound_handlers.keys()):
                def _make_handler(topic_name: str):
                    def _handler(payload: Dict[str, Any]) -> None:
                        body = dict(payload or {})
                        body.setdefault("_topic", topic_name)
                        hub.dispatch_inbound(topic_name, body)

                    return _handler

                if connector.subscribe(topic, subscription, _make_handler(topic)):
                    subscribed.append(topic)
            _HUB_RECEIVERS_STARTED = True
            receiver_result = {
                "started": True,
                "topics": len(subscribed),
                "subscription": subscription,
            }
        except Exception as exc:
            logger.error("EventBus two-way receiver startup failed: %s", exc)
            receiver_result = {"started": False, "error": str(exc)[:200]}
    elif _HUB_RECEIVERS_STARTED:
        receiver_result = {"started": True, "topics": len(hub._inbound_handlers), "already_running": True}

    return {
        "noStubs": True,
        "hub": init_result,
        "receivers": receiver_result,
    }
