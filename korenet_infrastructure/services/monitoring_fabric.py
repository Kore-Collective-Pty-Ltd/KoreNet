"""
KoreNet Monitoring Fabric
Real-time monitoring, event propagation, and alerting.
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

_DEFAULT_HUBS = ["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL"]

def _load_monitoring_hubs() -> List[str]:
    """Load monitoring hub list from KORENET_MONITORING_HUBS env var (comma-separated).
    Falls back to default list with a warning if not configured."""
    raw = os.environ.get("KORENET_MONITORING_HUBS", "").strip()
    if raw:
        hubs = [h.strip() for h in raw.split(",") if h.strip()]
        if hubs:
            return hubs
    _logger = logging.getLogger("KoreNet.MonitoringFabric")
    _logger.warning(
        "[MONITORING_HUBS_FALLBACK] KORENET_MONITORING_HUBS not configured. "
        "Using default hub list: %s. Set KORENET_MONITORING_HUBS=comma,separated,hubs "
        "to configure production monitoring destinations.",
        _DEFAULT_HUBS,
    )
    return list(_DEFAULT_HUBS)

logger = logging.getLogger("KoreNet.MonitoringFabric")


class MonitoringFabric:
    """
    Monitoring Fabric - real-time transaction and system monitoring.

    Responsibilities:
    - Event propagation
    - Real-time monitoring
    - Repair triggers
    - Visibility updates
    - Dashboard updates
    - Beneficiary status propagation
    """

    def __init__(self) -> None:
        self._events: List[Dict[str, Any]] = []
        self._alerts: List[Dict[str, Any]] = []
        self._subscribers: Dict[str, List[Callable]] = {}
        logger.info("MonitoringFabric initialized")

    def emit_event(
        self,
        event_type: str,
        kore_id: str,
        uetr: str,
        data: Optional[Dict[str, Any]] = None,
        severity: str = "INFO",
    ) -> Dict[str, Any]:
        """Emit a monitoring event."""
        event_id = f"EVT-{uuid.uuid4()}"
        event = {
            "event_id": event_id,
            "event_type": event_type,
            "kore_id": kore_id,
            "uetr": uetr,
            "data": data or {},
            "severity": severity,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._events.append(event)

        # Notify subscribers
        for handler in self._subscribers.get(event_type, []):
            try:
                handler(event)
            except Exception as exc:
                logger.error("Subscriber error for %s: %s", event_type, exc)

        # Auto-generate alert for high severity
        if severity in ("WARNING", "ERROR", "CRITICAL"):
            self._create_alert(event)

        logger.debug("Event emitted: %s %s %s", event_type, kore_id, severity)
        return event

    def _create_alert(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Create an alert from a high-severity event."""
        alert = {
            "alert_id": f"ALT-{uuid.uuid4()}",
            "event_id": event["event_id"],
            "event_type": event["event_type"],
            "kore_id": event["kore_id"],
            "severity": event["severity"],
            "acknowledged": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._alerts.append(alert)
        return alert

    def subscribe(self, event_type: str, handler: Callable) -> None:
        """Subscribe to a specific event type."""
        self._subscribers.setdefault(event_type, []).append(handler)

    def get_events_by_kore_id(self, kore_id: str) -> List[Dict[str, Any]]:
        """Get all events for a transaction."""
        return [e for e in self._events if e["kore_id"] == kore_id]

    def get_unacknowledged_alerts(self) -> List[Dict[str, Any]]:
        """Get all unacknowledged alerts."""
        return [a for a in self._alerts if not a["acknowledged"]]

    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert."""
        for alert in self._alerts:
            if alert["alert_id"] == alert_id:
                alert["acknowledged"] = True
                alert["acknowledged_at"] = datetime.now(timezone.utc).isoformat()
                return True
        return False

    def broadcast_visibility(
        self,
        kore_id: str,
        uetr: str,
        status: str,
        beneficiary_name: str = "",
        amount: float = 0.0,
        currency: str = "",
    ) -> Dict[str, Any]:
        """
        Broadcast transaction visibility to all monitoring hubs.
        """
        hubs = _load_monitoring_hubs()
        broadcast = {
            "broadcast_id": f"VIS-{uuid.uuid4()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "status": status,
            "beneficiary_name": beneficiary_name,
            "amount": amount,
            "currency": currency,
            "hubs_notified": hubs,
            "hub_count": len(hubs),
            "broadcast_at": datetime.now(timezone.utc).isoformat(),
        }

        # Emit visibility event
        self.emit_event(
            "VISIBILITY_BROADCAST",
            kore_id,
            uetr,
            data=broadcast,
            severity="INFO",
        )

        logger.info(
            "Visibility broadcast for %s to %d hubs: %s",
            kore_id, len(hubs), status,
        )
        return broadcast

    @property
    def total_events(self) -> int:
        return len(self._events)

    @property
    def total_alerts(self) -> int:
        return len(self._alerts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "MonitoringFabric",
            "total_events": self.total_events,
            "total_alerts": self.total_alerts,
            "unacknowledged_alerts": len(self.get_unacknowledged_alerts()),
            "subscriber_count": sum(
                len(handlers) for handlers in self._subscribers.values()
            ),
        }
