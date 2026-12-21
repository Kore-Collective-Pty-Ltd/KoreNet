"""
KoreNet Audit Trail Analytics Engine

Query engine for audit logs with trend analysis and anomaly detection.

Features:
- Full-text search across audit events
- Time-range filtering and aggregation
- Trend analysis (daily/weekly/monthly volumes)
- Anomaly detection (unusual activity patterns)
- User activity profiling
- Entity change tracking
- Export audit reports
- Real-time anomaly alerts
"""

import logging
import math
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.AuditAnalytics")


class AuditEventType(Enum):
    """Types of audit events."""
    PAYMENT_CREATED = "PAYMENT_CREATED"
    PAYMENT_STATE_CHANGED = "PAYMENT_STATE_CHANGED"
    PAYMENT_SETTLED = "PAYMENT_SETTLED"
    USER_LOGIN = "USER_LOGIN"
    USER_LOGOUT = "USER_LOGOUT"
    USER_PERMISSION_CHANGED = "USER_PERMISSION_CHANGED"
    CONFIG_CHANGED = "CONFIG_CHANGED"
    KEY_ROTATED = "KEY_ROTATED"
    COMPLIANCE_CHECK = "COMPLIANCE_CHECK"
    WEBHOOK_DELIVERED = "WEBHOOK_DELIVERED"
    SCHEDULE_EXECUTED = "SCHEDULE_EXECUTED"
    BACKUP_CREATED = "BACKUP_CREATED"
    FAILOVER_INITIATED = "FAILOVER_INITIATED"
    API_REQUEST = "API_REQUEST"


class AnomalyType(Enum):
    """Types of detected anomalies."""
    VOLUME_SPIKE = "VOLUME_SPIKE"
    UNUSUAL_HOUR = "UNUSUAL_HOUR"
    REPEATED_FAILURES = "REPEATED_FAILURES"
    NEW_IP_ADDRESS = "NEW_IP_ADDRESS"
    PRIVILEGE_ESCALATION = "PRIVILEGE_ESCALATION"
    RAPID_CONFIG_CHANGES = "RAPID_CONFIG_CHANGES"
    UNUSUAL_AMOUNT = "UNUSUAL_AMOUNT"


class AnomalySeverity(Enum):
    """Severity of detected anomaly."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class AuditEvent:
    """An audit trail event."""
    event_id: str = field(default_factory=lambda: f"AUD-{uuid.uuid4().hex[:10]}")
    event_type: AuditEventType = AuditEventType.API_REQUEST
    actor: str = "system"
    entity_type: str = ""
    entity_id: str = ""
    action: str = ""
    detail: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    user_agent: str = ""
    success: bool = True
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "actor": self.actor,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "action": self.action,
            "detail": self.detail,
            "ip_address": self.ip_address,
            "success": self.success,
            "timestamp": self.timestamp,
        }


@dataclass
class Anomaly:
    """A detected anomaly in audit data."""
    anomaly_id: str = field(default_factory=lambda: f"ANM-{uuid.uuid4().hex[:8]}")
    anomaly_type: AnomalyType = AnomalyType.VOLUME_SPIKE
    severity: AnomalySeverity = AnomalySeverity.WARNING
    description: str = ""
    actor: str = ""
    metric_value: float = 0.0
    baseline_value: float = 0.0
    deviation_pct: float = 0.0
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    acknowledged: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "anomaly_id": self.anomaly_id,
            "anomaly_type": self.anomaly_type.value,
            "severity": self.severity.value,
            "description": self.description,
            "actor": self.actor,
            "metric_value": round(self.metric_value, 2),
            "baseline_value": round(self.baseline_value, 2),
            "deviation_pct": round(self.deviation_pct, 2),
            "detected_at": self.detected_at,
            "acknowledged": self.acknowledged,
        }


@dataclass
class TrendData:
    """Aggregated trend data."""
    period: str = ""
    event_count: int = 0
    unique_actors: int = 0
    success_rate: float = 0.0
    top_event_types: Dict[str, int] = field(default_factory=dict)
    top_actors: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "period": self.period,
            "event_count": self.event_count,
            "unique_actors": self.unique_actors,
            "success_rate": round(self.success_rate, 4),
            "top_event_types": self.top_event_types,
            "top_actors": self.top_actors,
        }


class AuditAnalyticsEngine:
    """Analytics engine for audit trail data."""

    def __init__(self) -> None:
        self._events: List[AuditEvent] = []
        self._anomalies: List[Anomaly] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        logger.info("AuditAnalyticsEngine initialized")

    def ingest_event(
        self,
        event_type: str = "API_REQUEST",
        actor: str = "system",
        entity_type: str = "",
        entity_id: str = "",
        action: str = "",
        detail: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
        success: bool = True,
    ) -> AuditEvent:
        """Ingest a new audit event."""
        try:
            et = AuditEventType(event_type)
        except ValueError:
            et = AuditEventType.API_REQUEST

        event = AuditEvent(
            event_type=et,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            detail=detail or {},
            ip_address=ip_address,
            success=success,
        )
        self._events.append(event)

        # Check for anomalies
        self._check_anomalies(event)
        return event

    def ingest_batch(self, events: List[Dict[str, Any]]) -> int:
        """Ingest a batch of audit events."""
        count = 0
        for ev in events:
            self.ingest_event(**ev)
            count += 1
        return count

    def _check_anomalies(self, event: AuditEvent) -> None:
        """Check if the new event triggers any anomaly."""
        # Check for repeated failures (with deduplication)
        if not event.success:
            recent_failures = [
                e for e in self._events[-50:]
                if e.actor == event.actor and not e.success
            ]
            if len(recent_failures) >= 5:
                # Deduplicate: only fire if no existing unacknowledged anomaly for this actor
                already_flagged = any(
                    a for a in self._anomalies
                    if a.anomaly_type == AnomalyType.REPEATED_FAILURES
                    and a.actor == event.actor
                    and not a.acknowledged
                )
                if not already_flagged:
                    self._anomalies.append(Anomaly(
                        anomaly_type=AnomalyType.REPEATED_FAILURES,
                        severity=AnomalySeverity.WARNING,
                        description=f"Actor '{event.actor}' has {len(recent_failures)} recent failures",
                        actor=event.actor,
                        metric_value=float(len(recent_failures)),
                        baseline_value=1.0,
                        deviation_pct=float(len(recent_failures)) * 100,
                    ))

        # Check for volume spike using time-based windowing
        total = len(self._events)
        if total > 100:
            now = datetime.now(timezone.utc)
            window_seconds = 60.0  # 1-minute recent window
            recent_count = sum(
                1 for e in self._events[-50:]
                if (now - datetime.fromisoformat(e.timestamp)).total_seconds() <= window_seconds
            )
            # Estimate baseline: total events / elapsed minutes
            first_ts = datetime.fromisoformat(self._events[0].timestamp)
            elapsed_minutes = max(1.0, (now - first_ts).total_seconds() / 60.0)
            avg_per_minute = total / elapsed_minutes
            if recent_count > avg_per_minute * 3 and recent_count > 10:
                self._anomalies.append(Anomaly(
                    anomaly_type=AnomalyType.VOLUME_SPIKE,
                    severity=AnomalySeverity.CRITICAL,
                    description=f"Event volume spike: {recent_count} events in last {window_seconds:.0f}s vs avg {avg_per_minute:.1f}/min",
                    metric_value=float(recent_count),
                    baseline_value=avg_per_minute,
                    deviation_pct=((recent_count - avg_per_minute) / max(1, avg_per_minute)) * 100,
                ))

    def search(
        self,
        query: str = "",
        event_type: Optional[str] = None,
        actor: Optional[str] = None,
        entity_type: Optional[str] = None,
        success: Optional[bool] = None,
        from_time: Optional[str] = None,
        to_time: Optional[str] = None,
        limit: int = 100,
    ) -> List[AuditEvent]:
        """Search audit events with filters."""
        results = list(self._events)

        if event_type:
            results = [e for e in results if e.event_type.value == event_type]
        if actor:
            results = [e for e in results if actor.lower() in e.actor.lower()]
        if entity_type:
            results = [e for e in results if entity_type.lower() in e.entity_type.lower()]
        if success is not None:
            results = [e for e in results if e.success == success]
        if from_time:
            results = [e for e in results if e.timestamp >= from_time]
        if to_time:
            results = [e for e in results if e.timestamp <= to_time]
        if query:
            q = query.lower()
            results = [
                e for e in results
                if q in e.actor.lower() or q in e.action.lower() or q in e.entity_id.lower()
                or q in e.entity_type.lower() or q in str(e.detail).lower()
            ]

        return sorted(results, key=lambda e: e.timestamp, reverse=True)[:limit]

    def get_trends(self, period: str = "daily", days: int = 7) -> List[TrendData]:
        """Get audit event trends."""
        now = datetime.now(timezone.utc)
        trends = []

        for i in range(days):
            day = now - timedelta(days=i)
            day_str = day.strftime("%Y-%m-%d")
            day_events = [e for e in self._events if e.timestamp.startswith(day_str)]

            if day_events:
                actors = set(e.actor for e in day_events)
                type_counts = Counter(e.event_type.value for e in day_events)
                actor_counts = Counter(e.actor for e in day_events)
                success_count = sum(1 for e in day_events if e.success)

                trends.append(TrendData(
                    period=day_str,
                    event_count=len(day_events),
                    unique_actors=len(actors),
                    success_rate=success_count / len(day_events),
                    top_event_types=dict(type_counts.most_common(5)),
                    top_actors=dict(actor_counts.most_common(5)),
                ))
            else:
                trends.append(TrendData(period=day_str))

        return trends

    def get_actor_profile(self, actor: str) -> Dict[str, Any]:
        """Get activity profile for a specific actor."""
        actor_events = [e for e in self._events if e.actor == actor]
        if not actor_events:
            return {"actor": actor, "total_events": 0}

        type_counts = Counter(e.event_type.value for e in actor_events)
        entity_counts = Counter(e.entity_type for e in actor_events if e.entity_type)
        ip_set = set(e.ip_address for e in actor_events if e.ip_address)
        success_count = sum(1 for e in actor_events if e.success)

        return {
            "actor": actor,
            "total_events": len(actor_events),
            "success_rate": round(success_count / len(actor_events), 4),
            "event_types": dict(type_counts.most_common(10)),
            "entity_types": dict(entity_counts.most_common(10)),
            "ip_addresses": sorted(ip_set),
            "first_seen": actor_events[0].timestamp,
            "last_seen": actor_events[-1].timestamp,
        }

    def list_anomalies(self, acknowledged: Optional[bool] = None) -> List[Anomaly]:
        anomalies = list(self._anomalies)
        if acknowledged is not None:
            anomalies = [a for a in anomalies if a.acknowledged == acknowledged]
        return sorted(anomalies, key=lambda a: a.detected_at, reverse=True)

    def acknowledge_anomaly(self, anomaly_id: str) -> Anomaly:
        for anomaly in self._anomalies:
            if anomaly.anomaly_id == anomaly_id:
                anomaly.acknowledged = True
                return anomaly
        raise ValueError(f"Anomaly {anomaly_id} not found")

    def generate_seed_data(self, count: int = 50) -> int:
        """Generate seed audit events for testing."""
        actors = ["admin", "system", "api_gateway", "scheduler", "compliance_bot", "user_bryan"]
        entity_types = ["payment", "user", "config", "schedule", "webhook", "backup"]
        actions = ["create", "update", "delete", "read", "execute", "approve", "reject"]
        event_types = [et.value for et in AuditEventType]

        for i in range(count):
            self.ingest_event(
                event_type=event_types[i % len(event_types)],
                actor=actors[i % len(actors)],
                entity_type=entity_types[i % len(entity_types)],
                entity_id=f"ENT-{uuid.uuid4().hex[:8]}",
                action=actions[i % len(actions)],
                ip_address=f"10.0.{(i // 256) % 256 + 1}.{i % 256 + 1}",
                success=True,
            )
        return count

    def get_dashboard(self) -> Dict[str, Any]:
        all_events = self._events
        actors = set(e.actor for e in all_events)
        type_counts = Counter(e.event_type.value for e in all_events)
        return {
            "total_events": len(all_events),
            "unique_actors": len(actors),
            "success_rate": round(sum(1 for e in all_events if e.success) / max(1, len(all_events)), 4),
            "event_types": dict(type_counts.most_common(10)),
            "total_anomalies": len(self._anomalies),
            "unacknowledged_anomalies": sum(1 for a in self._anomalies if not a.acknowledged),
            "initialized_at": self._initialized_at,
        }
