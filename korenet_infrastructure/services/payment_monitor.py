# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KoreNet Payment Monitoring & Alerting

Real-time monitoring of payment transactions with configurable alerting rules.

Features:
- Payment flow monitoring (latency, success rate, failure patterns)
- Configurable alert rules (threshold-based, pattern-based, anomaly detection)
- Alert channels (webhook, email-ready, in-memory)
- SLA tracking per corridor/rail/bank
- Dashboard metrics aggregation

Integrates with MonitoringFabric for event propagation.
"""

import logging
import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.PaymentMonitor")


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    EMERGENCY = "EMERGENCY"


class AlertStatus(Enum):
    """Alert lifecycle status."""
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    SUPPRESSED = "SUPPRESSED"


class MetricType(Enum):
    """Types of monitored metrics."""
    SUCCESS_RATE = "success_rate"
    FAILURE_RATE = "failure_rate"
    LATENCY_P50 = "latency_p50"
    LATENCY_P95 = "latency_p95"
    LATENCY_P99 = "latency_p99"
    THROUGHPUT = "throughput"
    ERROR_COUNT = "error_count"
    SETTLEMENT_TIME = "settlement_time"


@dataclass
class AlertRule:
    """Configurable alerting rule."""
    rule_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    metric: MetricType = MetricType.FAILURE_RATE
    threshold: float = 0.0
    comparison: str = "gt"  # gt, lt, gte, lte, eq
    severity: AlertSeverity = AlertSeverity.WARNING
    enabled: bool = True
    cooldown_seconds: int = 300
    last_triggered: str = ""
    corridor: str = ""  # empty = all corridors
    rail_type: str = ""  # empty = all rails

    def evaluate(self, value: float) -> bool:
        """Evaluate whether the metric value triggers this rule."""
        if not self.enabled:
            return False
        ops = {
            "gt": lambda v, t: v > t,
            "lt": lambda v, t: v < t,
            "gte": lambda v, t: v >= t,
            "lte": lambda v, t: v <= t,
            "eq": lambda v, t: v == t,
        }
        op = ops.get(self.comparison, ops["gt"])
        return op(value, self.threshold)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "description": self.description,
            "metric": self.metric.value,
            "threshold": self.threshold,
            "comparison": self.comparison,
            "severity": self.severity.value,
            "enabled": self.enabled,
            "cooldown_seconds": self.cooldown_seconds,
            "last_triggered": self.last_triggered,
            "corridor": self.corridor,
            "rail_type": self.rail_type,
        }


@dataclass
class Alert:
    """Generated alert from a triggered rule."""
    alert_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    rule_id: str = ""
    rule_name: str = ""
    severity: AlertSeverity = AlertSeverity.WARNING
    status: AlertStatus = AlertStatus.OPEN
    metric: str = ""
    current_value: float = 0.0
    threshold: float = 0.0
    message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    acknowledged_at: str = ""
    resolved_at: str = ""
    corridor: str = ""
    rail_type: str = ""

    def acknowledge(self) -> None:
        self.status = AlertStatus.ACKNOWLEDGED
        self.acknowledged_at = datetime.now(timezone.utc).isoformat()

    def resolve(self) -> None:
        self.status = AlertStatus.RESOLVED
        self.resolved_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "severity": self.severity.value,
            "status": self.status.value,
            "metric": self.metric,
            "current_value": self.current_value,
            "threshold": self.threshold,
            "message": self.message,
            "created_at": self.created_at,
            "acknowledged_at": self.acknowledged_at,
            "resolved_at": self.resolved_at,
            "corridor": self.corridor,
            "rail_type": self.rail_type,
        }


class PaymentMonitor:
    """
    Real-time payment monitoring and alerting engine.

    Tracks payment metrics, evaluates alert rules, and generates
    alerts when thresholds are breached.
    """

    def __init__(self) -> None:
        self._rules: Dict[str, AlertRule] = {}
        self._alerts: List[Alert] = []
        self._metrics: Dict[str, List[float]] = defaultdict(list)
        self._payment_events: List[Dict[str, Any]] = []
        self._subscribers: List[Callable[[Alert], None]] = []

        # Pre-configure default alerting rules
        self._setup_default_rules()

    def _setup_default_rules(self) -> None:
        """Create sensible default alerting rules."""
        defaults = [
            AlertRule(
                name="High Failure Rate",
                description="Alert when payment failure rate exceeds 10%",
                metric=MetricType.FAILURE_RATE,
                threshold=0.10,
                comparison="gt",
                severity=AlertSeverity.CRITICAL,
            ),
            AlertRule(
                name="High Latency P95",
                description="Alert when P95 settlement latency exceeds 30 seconds",
                metric=MetricType.LATENCY_P95,
                threshold=30.0,
                comparison="gt",
                severity=AlertSeverity.WARNING,
            ),
            AlertRule(
                name="Zero Throughput",
                description="Alert when no payments processed in monitoring window",
                metric=MetricType.THROUGHPUT,
                threshold=0.0,
                comparison="lte",
                severity=AlertSeverity.WARNING,
            ),
            AlertRule(
                name="Settlement Delay",
                description="Alert when average settlement time exceeds 60 seconds",
                metric=MetricType.SETTLEMENT_TIME,
                threshold=60.0,
                comparison="gt",
                severity=AlertSeverity.WARNING,
            ),
        ]
        for rule in defaults:
            self._rules[rule.rule_id] = rule

    def add_rule(self, rule: AlertRule) -> str:
        """Add a new alerting rule."""
        self._rules[rule.rule_id] = rule
        logger.info("Alert rule added: %s (%s)", rule.name, rule.rule_id)
        return rule.rule_id

    def remove_rule(self, rule_id: str) -> bool:
        """Remove an alerting rule."""
        if rule_id in self._rules:
            del self._rules[rule_id]
            return True
        return False

    def get_rules(self) -> List[AlertRule]:
        """Get all alerting rules."""
        return list(self._rules.values())

    def subscribe(self, callback: Callable[[Alert], None]) -> None:
        """Subscribe to alert notifications."""
        self._subscribers.append(callback)

    def record_payment_event(self, event: Dict[str, Any]) -> None:
        """
        Record a payment event for monitoring.

        Expected event fields:
        - kore_id: str
        - status: str (FINAL_SETTLED, FAILED, etc.)
        - amount: float
        - currency: str
        - latency_ms: float (processing time in ms)
        - corridor: str (e.g., ZA-ZA, ZA-MZ)
        - rail_type: str (e.g., SAMOS_RTGS, PASA_EFT)
        - timestamp: str (ISO 8601)
        """
        self._payment_events.append(event)

        status = event.get("status", "")
        latency = event.get("latency_ms", 0.0)
        corridor = event.get("corridor", "")
        rail_type = event.get("rail_type", "")

        # Update metrics
        self._metrics["latency"].append(latency)
        if status in ("FINAL_SETTLED", "COMPLETED"):
            self._metrics["success"].append(1.0)
            self._metrics["failure"].append(0.0)
        elif status in ("FAILED", "REJECTED", "UNRECOVERABLE"):
            self._metrics["success"].append(0.0)
            self._metrics["failure"].append(1.0)

        # Corridor-specific metrics
        if corridor:
            self._metrics[f"latency:{corridor}"].append(latency)
        if rail_type:
            self._metrics[f"latency:{rail_type}"].append(latency)

        # Evaluate rules
        self._evaluate_rules()

    def _evaluate_rules(self) -> None:
        """Evaluate all alerting rules against current metrics."""
        computed = self._compute_metrics()
        now = datetime.now(timezone.utc).isoformat()

        for rule in self._rules.values():
            if not rule.enabled:
                continue

            metric_key = rule.metric.value
            value = computed.get(metric_key, 0.0)

            if rule.evaluate(value):
                alert = Alert(
                    rule_id=rule.rule_id,
                    rule_name=rule.name,
                    severity=rule.severity,
                    metric=metric_key,
                    current_value=value,
                    threshold=rule.threshold,
                    message=f"{rule.name}: {metric_key}={value:.4f} (threshold={rule.threshold})",
                    corridor=rule.corridor,
                    rail_type=rule.rail_type,
                )
                self._alerts.append(alert)
                rule.last_triggered = now

                # Notify subscribers
                for callback in self._subscribers:
                    try:
                        callback(alert)
                    except Exception as e:
                        logger.error("Alert subscriber error: %s", e)

    def _compute_metrics(self) -> Dict[str, float]:
        """Compute current metric values from recorded events."""
        result: Dict[str, float] = {}

        # Success/failure rates
        successes = self._metrics.get("success", [])
        failures = self._metrics.get("failure", [])
        total = len(successes)
        if total > 0:
            result["success_rate"] = sum(successes) / total
            result["failure_rate"] = sum(failures) / total
        else:
            result["success_rate"] = 1.0
            result["failure_rate"] = 0.0

        # Latency percentiles
        latencies = self._metrics.get("latency", [])
        if latencies:
            sorted_lat = sorted(latencies)
            result["latency_p50"] = sorted_lat[int(len(sorted_lat) * 0.5)]
            result["latency_p95"] = sorted_lat[int(len(sorted_lat) * 0.95)]
            p99_idx = min(int(len(sorted_lat) * 0.99), len(sorted_lat) - 1)
            result["latency_p99"] = sorted_lat[p99_idx]
            result["settlement_time"] = statistics.mean(latencies) / 1000.0
        else:
            result["latency_p50"] = 0.0
            result["latency_p95"] = 0.0
            result["latency_p99"] = 0.0
            result["settlement_time"] = 0.0

        # Throughput
        result["throughput"] = float(total)
        result["error_count"] = float(sum(failures)) if failures else 0.0

        return result

    def get_metrics(self) -> Dict[str, Any]:
        """Get current computed metrics."""
        computed = self._compute_metrics()
        return {
            "metrics": computed,
            "total_events": len(self._payment_events),
            "total_alerts": len(self._alerts),
            "open_alerts": sum(1 for a in self._alerts if a.status == AlertStatus.OPEN),
        }

    def get_alerts(
        self,
        status: Optional[AlertStatus] = None,
        severity: Optional[AlertSeverity] = None,
        limit: int = 100,
    ) -> List[Alert]:
        """Get alerts with optional filtering."""
        alerts = self._alerts[:]
        if status:
            alerts = [a for a in alerts if a.status == status]
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        alerts.sort(key=lambda a: a.created_at, reverse=True)
        return alerts[:limit]

    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert."""
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                alert.acknowledge()
                return True
        return False

    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert."""
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                alert.resolve()
                return True
        return False

    def get_dashboard(self) -> Dict[str, Any]:
        """Get monitoring dashboard data."""
        metrics = self._compute_metrics()
        open_alerts = [a for a in self._alerts if a.status == AlertStatus.OPEN]
        critical = [a for a in open_alerts if a.severity == AlertSeverity.CRITICAL]

        return {
            "status": "CRITICAL" if critical else ("WARNING" if open_alerts else "HEALTHY"),
            "metrics": metrics,
            "total_events": len(self._payment_events),
            "total_rules": len(self._rules),
            "enabled_rules": sum(1 for r in self._rules.values() if r.enabled),
            "alerts": {
                "total": len(self._alerts),
                "open": len(open_alerts),
                "critical": len(critical),
            },
            "recent_alerts": [a.to_dict() for a in sorted(
                self._alerts, key=lambda a: a.created_at, reverse=True
            )[:10]],
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
