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

import logging
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger("korenet.event_bus_singleton")

VERSION = "7.7.7"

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
    Never raises — logs errors and continues in degraded mode.
    """
    global _event_bus, _teams, _initialized
    if _initialized:
        return
    try:
        from korenet_infrastructure.sovereign.teams_graph_integration import (
            TeamsGraphIntegration,
        )
        from korenet_infrastructure.middleware.event_bus_connector import EventBusConnector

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
        logger.error("Event bus singleton init failed: %s — operating in degraded mode", exc)
        _initialized = True  # mark as attempted, avoid infinite retry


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
        logger.debug("_publish fire-and-forget suppressed error topic=%s: %s", topic, exc)


def publish_compliance(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to compliance-events topic."""
    _publish("compliance-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_enforcement(event_type: str, details: Dict, severity: str = "WARNING") -> None:
    """Convenience: publish to enforcement-events topic."""
    _publish("enforcement-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_settlement(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to settlement-events topic."""
    _publish("settlement-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_security(event_type: str, details: Dict, severity: str = "WARNING") -> None:
    """Convenience: publish to security-events topic."""
    _publish("security-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_control_plane(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to control-plane-events topic."""
    _publish("control-plane-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_vault(event_type: str, details: Dict, severity: str = "INFO") -> None:
    """Convenience: publish to vault-events topic."""
    _publish("vault-events", {
        "event_type": event_type,
        "severity": severity,
        "details": details,
        "sovereign_version": VERSION,
    })


def publish_arming_transition(
    system: str,
    old_state: str,
    new_state: str,
    commanded_by: str = "SOVEREIGN",
) -> None:
    """Convenience: publish to arming-transitions topic (GBCC Command channel)."""
    _publish("arming-transitions", {
        "event_type": "ARMING_TRANSITION",
        "system": system,
        "old_state": old_state,
        "new_state": new_state,
        "commanded_by": commanded_by,
        "severity": "INFO",
        "sovereign_version": VERSION,
    })
