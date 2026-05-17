"""KoreNet Sovereign Control-Plane Event Bus Singleton — v7.7.7.

Provides a process-wide, thread-safe singleton for the EventBusConnector
wired to TeamsGraphIntegration.  Import and call *_publish()* from any
sovereign module — no manual setup required.

Usage:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
    _eb_publish("compliance-events", {"event_type": "AML_ALERT", ...})

Environment vars (from koreconfigsa via fcmo_env.sh):
    SERVICE_BUS_CONNECTION_STRING — Azure Service Bus connection string
    SERVICE_BUS_NAMESPACE         — FQDN of the Service Bus namespace
    SUPERADMIN_JWT_TOKEN          — Bearer token for sovereign API calls
    UNIVERSAL_LICK_HMAC_KEY       — LICK HMAC-SHA256 signing key
"""

from __future__ import annotations

import json as _json
import logging
import os as _os
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger("korenet.event_bus_singleton")

VERSION = "7.7.7"

# ---------------------------------------------------------------------------
# Emergency direct Event Hub publisher — bypasses the Service Bus singleton.
# Used on init failure, publish failure, or ImportError in dependent modules.
# Requires KORENET_EVENTHUB_CONNECTION_STRING env var. Never raises.
# ---------------------------------------------------------------------------
try:
    from azure.eventhub import EventHubProducerClient as _EHProducer  # type: ignore
    from azure.eventhub import EventData as _EHData  # type: ignore
    _EH_SDK_AVAILABLE = True
except ImportError:
    _EH_SDK_AVAILABLE = False


def _emergency_eh_publish(event_type: str, details: Dict) -> None:
    """Last-resort direct Event Hub publish when the Service Bus singleton is down.

    Routes to korenet-infrastructure-errors hub (override via
    KORENET_EVENTHUB_ERROR_HUB env var). Never raises.
    """
    conn = _os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
    hub = _os.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
    if not conn or not _EH_SDK_AVAILABLE:
        return
    try:
        payload = _json.dumps(
            {"event_type": event_type, "severity": "CRITICAL",
             "sovereign_version": VERSION, **details},
            default=str,
        ).encode()
        client = _EHProducer.from_connection_string(conn, eventhub_name=hub)
        with client:
            batch = client.create_batch()
            batch.add(_EHData(payload))
            client.send_batch(batch)
    except Exception:
        pass  # absolute last resort — logger has already captured the error


# ---------------------------------------------------------------------------
# Process-wide singletons
# ---------------------------------------------------------------------------
_event_bus: Optional[Any] = None
_teams: Optional[Any] = None
_lock = threading.Lock()
_initialized = False


def _init() -> None:
    """Lazy-initialize EventBusConnector + TeamsGraphIntegration.

    Called once on first use.  Thread-safe via module-level _lock.
    Raises on failure — degraded mode is not permitted in production.
    """
    global _event_bus, _teams, _initialized
    if _initialized:
        return
    try:
        from korenet_infrastructure.middleware.event_bus_connector import (
            EventBusConnector,
        )
        from korenet_infrastructure.sovereign.teams_graph_integration import (
            TeamsGraphIntegration,
        )

        _teams = TeamsGraphIntegration()
        _teams.initialize()

        _event_bus = EventBusConnector()
        _event_bus.attach_teams(_teams)

        _initialized = True
        logger.info(
            "KoreNet Event Bus Singleton initialized — v%s — connector=%s",
            VERSION,
            getattr(_event_bus, "connector_id", "N/A"),
        )
    except Exception as exc:
        logger.critical(
            "[PRODUCTION-ENFORCEMENT] Event bus singleton init failed: %s — service cannot start", exc
        )
        _emergency_eh_publish("EVENT_BUS_INIT_FAILURE", {
            "error": str(exc),
            "error_type": type(exc).__name__,
            "source": "event_bus_singleton._init",
            "severity": "CRITICAL",
        })
        raise RuntimeError(
            f"[PRODUCTION-ENFORCEMENT] Event bus initialization failed: {exc}. "
            "Degraded mode is not permitted in production."
        ) from exc


def get_event_bus() -> Optional[Any]:
    """Return the process-wide EventBusConnector, initializing on first call."""
    with _lock:
        _init()
    return _event_bus


def get_teams() -> Optional[Any]:
    """Return the process-wide TeamsGraphIntegration, initializing on first call."""
    with _lock:
        _init()
    return _teams


def _publish(topic: str, payload: Dict) -> None:
    """Thread-safe fire-and-forget publish to a Service Bus topic.

    Never raises.  Any failure is logged silently so calling sovereign
    modules are never blocked by event bus errors.

    Args:
        topic:   Service Bus topic name  (e.g. "compliance-events")
        payload: JSON-serializable dict  (will be enveloped with event_id + timestamp)
    """
    try:
        bus = get_event_bus()
        if bus is not None:
            bus.publish(topic, payload)
    except Exception as exc:
        logger.error(
            "_publish failed topic=%s: %s — routing error to Event Hub", topic, exc
        )
        _emergency_eh_publish("EVENT_BUS_PUBLISH_FAILURE", {
            "topic": topic,
            "error": str(exc),
            "error_type": type(exc).__name__,
            "source": "event_bus_singleton._publish",
        })


def publish_compliance(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to compliance-events topic."""
    _publish(
        "compliance-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_enforcement(
    event_type: str, details: Dict, severity: str = "WARNING"
) -> None:
    """Convenience: publish to enforcement-events topic."""
    _publish(
        "enforcement-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_settlement(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to settlement-events topic."""
    _publish(
        "settlement-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_security(event_type: str, details: Dict, severity: str = "WARNING") -> None:
    """Convenience: publish to security-events topic."""
    _publish(
        "security-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_control_plane(
    event_type: str, details: Dict, severity: str = "INFO"
) -> None:
    """Convenience: publish to control-plane-events topic."""
    _publish(
        "control-plane-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_vault(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to vault-events topic."""
    _publish(
        "vault-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_arming_transition(
    system: str,
    old_state: str,
    new_state: str,
    commanded_by: str = "SOVEREIGN",
) -> None:
    """Convenience: publish to arming-transitions topic (GBCC Command channel)."""
    _publish(
        "arming-transitions",
        {
            "event_type": "ARMING_TRANSITION",
            "system": system,
            "old_state": old_state,
            "new_state": new_state,
            "commanded_by": commanded_by,
            "severity": "INFO",
            "sovereign_version": VERSION,
        },
    )


# ---------------------------------------------------------------------------
# Two-way integration publishers — toggles, corridors, connectors,
# middleware, rails, accounts, nostros, vaults, ledgers, control planes,
# agents, personas, bots, teams
# ---------------------------------------------------------------------------


def publish_toggle(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to toggle-events topic — corridor toggles, feature toggles."""
    _publish(
        "toggle-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_corridor(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to corridor-events topic — corridor lifecycle and mesh updates."""
    _publish(
        "corridor-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_connector(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to connector-events topic — bank/rail connector status."""
    _publish(
        "connector-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_middleware(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to middleware-events topic — middleware pipeline transitions."""
    _publish(
        "middleware-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_rail(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to rail-events topic — rail switches, rail health, PASA/RTGS updates."""
    _publish(
        "rail-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_account(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to account-events topic — sub-account lifecycle."""
    _publish(
        "account-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_nostro(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to nostro-events topic — nostro/vostro reconciliation."""
    _publish(
        "nostro-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_ledger(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to ledger-events topic — ledger postings, finality, repairs."""
    _publish(
        "ledger-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_agent(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to agent-fleet-events topic — agent lifecycle and task events."""
    _publish(
        "agent-fleet-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_persona(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to persona-events topic — sovereign persona actions."""
    _publish(
        "persona-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_bot(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to bot-events topic — Copilot Studio / Teams bot lifecycle."""
    _publish(
        "bot-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )


def publish_teams(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Publish to teams-events topic — Teams channel routing confirmations."""
    _publish(
        "teams-events",
        {
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "sovereign_version": VERSION,
        },
    )
