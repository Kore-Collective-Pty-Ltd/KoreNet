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
from datetime import datetime as _datetime, timezone as _timezone
from typing import Any, Dict, Optional

logger = logging.getLogger("korenet.event_bus_singleton")

# ---------------------------------------------------------------------------
# Publish activity tracking — feeds the EventBus silence watchdog
# (korenet_infrastructure.services.eventbus_silence_watchdog). In-process only:
# records the timestamp of each successful _publish per topic and the number of
# lost-event [EVENTBUS-SILENCE] markers emitted.
# ---------------------------------------------------------------------------
_TOPIC_LAST_PUBLISH: Dict[str, str] = {}
_SILENCE_MARKERS = 0


def _record_publish(topic: str) -> None:
    _TOPIC_LAST_PUBLISH[topic] = _datetime.now(_timezone.utc).isoformat()


def get_topic_last_publish_at(topic: str) -> Optional[str]:
    """ISO timestamp of the last successful publish to ``topic`` (None if none)."""
    return _TOPIC_LAST_PUBLISH.get(topic)


def get_silence_marker_count() -> int:
    """Number of lost-event [EVENTBUS-SILENCE] markers emitted in-process."""
    return _SILENCE_MARKERS


def _mark_event_lost(event_type: str, reason: str) -> None:
    """Emit the scrapeable silence marker for a lost event and count it."""
    global _SILENCE_MARKERS
    _SILENCE_MARKERS += 1
    logger.critical(
        "[EVENTBUS-SILENCE] %s — event_type=%s is LOST "
        "(Service Bus AND Event Hub unreachable/unconfigured)",
        reason, event_type,
    )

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
        # The emergency channel is unavailable — the event this publish was
        # trying to save is lost. Mark it so silence detection can see it.
        _mark_event_lost(
            event_type,
            "emergency Event Hub publish skipped: no connection string or SDK",
        )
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
    except Exception as eh_exc:
        # Absolute last resort — if the emergency hub is also unreachable the
        # event is gone, so emit the loudest possible log record instead of a
        # bare pass (EventBus-silence detection scrapes for this marker).
        _mark_event_lost(
            event_type,
            f"emergency Event Hub publish failed ({type(eh_exc).__name__}): {eh_exc}",
        )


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


def _publish(topic: str, payload: Dict) -> bool:
    """Thread-safe fire-and-forget publish to a Service Bus topic.

    Never raises. Returns True only when Service Bus acknowledges the publish.
    Failures are logged and sent to the emergency channel when available.

    Args:
        topic:   Service Bus topic name  (e.g. "compliance-events")
        payload: JSON-serializable dict  (will be enveloped with event_id + timestamp)
    """
    try:
        bus = get_event_bus()
        if bus is None:
            status = "BUS_UNAVAILABLE"
        else:
            result = bus.publish(topic, payload)
            status = (
                result.get("status")
                if isinstance(result, dict)
                else "INVALID_RESPONSE"
            )
            if status == "OK":
                expected_id = payload.get("event_id")
                if result.get("topic") == topic and (
                    not expected_id or result.get("event_id") == expected_id
                ):
                    _record_publish(topic)
                    return True
                status = "INVALID_ACKNOWLEDGEMENT"
            elif not isinstance(status, str) or not status:
                status = "INVALID_RESPONSE"
        logger.error(
            "_publish non-OK status topic=%s status=%s — routing to Event Hub",
            topic,
            status,
        )
        _emergency_eh_publish(
            "EVENT_BUS_PUBLISH_FAILURE",
            {
                "topic": topic,
                "publish_status": status,
                "source": "event_bus_singleton._publish",
            },
        )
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
    return False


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
