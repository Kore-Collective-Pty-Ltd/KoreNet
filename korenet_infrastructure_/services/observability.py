"""
KoreNet Observability Stack

Prometheus metrics, distributed tracing, alerting rules, and Grafana dashboard config.

Features:
- Prometheus-compatible metrics collection (counters, gauges, histograms)
- OpenTelemetry-compatible distributed tracing with span context
- Alerting rules engine with configurable thresholds
- Grafana dashboard JSON generation for KoreNet panels
- Health check aggregation across all services
- Log correlation with trace IDs
- SLA/SLO monitoring
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.Observability")


class MetricType(Enum):
    """Prometheus metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


class AlertState(Enum):
    """Alert state."""
    OK = "OK"
    PENDING = "PENDING"
    FIRING = "FIRING"
    RESOLVED = "RESOLVED"


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    PAGE = "page"


@dataclass
class PrometheusMetric:
    """A Prometheus-compatible metric."""
    name: str = ""
    metric_type: MetricType = MetricType.COUNTER
    help_text: str = ""
    labels: Dict[str, str] = field(default_factory=dict)
    value: float = 0.0
    buckets: List[float] = field(default_factory=list)
    histogram_counts: Dict[str, int] = field(default_factory=dict)
    updated_at: str = ""

    def to_prometheus(self) -> str:
        """Export in Prometheus text format."""
        labels_str = ""
        if self.labels:
            pairs = [f'{k}="{v}"' for k, v in self.labels.items()]
            labels_str = "{" + ",".join(pairs) + "}"

        lines = [
            f"# HELP {self.name} {self.help_text}",
            f"# TYPE {self.name} {self.metric_type.value}",
            f"{self.name}{labels_str} {self.value}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.metric_type.value,
            "help": self.help_text,
            "labels": self.labels,
            "value": self.value,
            "updated_at": self.updated_at,
        }


@dataclass
class TraceSpan:
    """An OpenTelemetry-compatible trace span."""
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    span_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    parent_span_id: str = ""
    operation_name: str = ""
    service_name: str = "korenet-api"
    status: str = "OK"
    start_time: float = 0.0
    end_time: float = 0.0
    duration_ms: float = 0.0
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "operation_name": self.operation_name,
            "service_name": self.service_name,
            "status": self.status,
            "duration_ms": round(self.duration_ms, 2),
            "attributes": self.attributes,
            "events_count": len(self.events),
        }


@dataclass
class AlertRule:
    """An alerting rule with threshold."""
    rule_id: str = field(default_factory=lambda: f"ALR-{uuid.uuid4().hex[:8]}")
    name: str = ""
    metric_name: str = ""
    condition: str = ">"
    threshold: float = 0.0
    duration_seconds: int = 60
    severity: AlertSeverity = AlertSeverity.WARNING
    state: AlertState = AlertState.OK
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    last_evaluated: str = ""
    fired_at: str = ""
    resolved_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "metric_name": self.metric_name,
            "condition": f"{self.condition} {self.threshold}",
            "duration_seconds": self.duration_seconds,
            "severity": self.severity.value,
            "state": self.state.value,
            "last_evaluated": self.last_evaluated,
            "fired_at": self.fired_at,
            "resolved_at": self.resolved_at,
        }


@dataclass
class SLOTarget:
    """Service Level Objective target."""
    name: str = ""
    target_percentage: float = 99.9
    window_days: int = 30
    total_requests: int = 0
    successful_requests: int = 0
    current_percentage: float = 100.0
    budget_remaining: float = 100.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "target": self.target_percentage,
            "window_days": self.window_days,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "current": round(self.current_percentage, 3),
            "budget_remaining": round(self.budget_remaining, 3),
            "in_budget": self.current_percentage >= self.target_percentage,
        }


class ObservabilityManager:
    """
    Full observability stack for KoreNet.

    Provides Prometheus metrics, OpenTelemetry tracing, alerting,
    and Grafana dashboard generation.
    """

    def __init__(self) -> None:
        self._metrics: Dict[str, PrometheusMetric] = {}
        self._traces: List[TraceSpan] = []
        self._active_spans: Dict[str, TraceSpan] = {}
        self._alert_rules: Dict[str, AlertRule] = {}
        self._alert_history: List[Dict[str, Any]] = []
        self._slo_targets: Dict[str, SLOTarget] = {}

        self._register_default_metrics()
        self._register_default_alerts()
        self._register_default_slos()
        logger.info("ObservabilityManager initialized with %d metrics, %d alerts, %d SLOs",
                     len(self._metrics), len(self._alert_rules), len(self._slo_targets))

    def _register_default_metrics(self) -> None:
        """Register default KoreNet metrics."""
        defaults = [
            ("korenet_http_requests_total", MetricType.COUNTER, "Total HTTP requests"),
            ("korenet_http_request_duration_seconds", MetricType.HISTOGRAM, "HTTP request duration in seconds"),
            ("korenet_http_errors_total", MetricType.COUNTER, "Total HTTP errors"),
            ("korenet_payments_processed_total", MetricType.COUNTER, "Total payments processed"),
            ("korenet_payments_settled_total", MetricType.COUNTER, "Total payments settled"),
            ("korenet_payments_failed_total", MetricType.COUNTER, "Total payments failed"),
            ("korenet_payment_processing_duration_seconds", MetricType.HISTOGRAM, "Payment processing duration"),
            ("korenet_compliance_screenings_total", MetricType.COUNTER, "Total compliance screenings"),
            ("korenet_compliance_blocked_total", MetricType.COUNTER, "Total blocked by compliance"),
            ("korenet_webhook_deliveries_total", MetricType.COUNTER, "Total webhook deliveries"),
            ("korenet_webhook_failures_total", MetricType.COUNTER, "Total webhook delivery failures"),
            ("korenet_rate_limit_rejected_total", MetricType.COUNTER, "Total rate limit rejections"),
            ("korenet_active_connections", MetricType.GAUGE, "Active connections"),
            ("korenet_queue_depth", MetricType.GAUGE, "Message queue depth"),
            ("korenet_db_connection_pool_size", MetricType.GAUGE, "Database connection pool size"),
            ("korenet_db_query_duration_seconds", MetricType.HISTOGRAM, "Database query duration"),
            ("korenet_grpc_calls_total", MetricType.COUNTER, "Total gRPC calls"),
            ("korenet_settlement_latency_seconds", MetricType.HISTOGRAM, "Settlement latency"),
            ("korenet_tenant_requests_total", MetricType.COUNTER, "Total tenant-scoped requests"),
            ("korenet_security_events_total", MetricType.COUNTER, "Total security events"),
        ]
        for name, mtype, help_text in defaults:
            self._metrics[name] = PrometheusMetric(
                name=name, metric_type=mtype, help_text=help_text,
            )

    def _register_default_alerts(self) -> None:
        """Register default alerting rules."""
        alerts = [
            AlertRule(name="HighErrorRate", metric_name="korenet_http_errors_total",
                      condition=">", threshold=50, duration_seconds=300,
                      severity=AlertSeverity.CRITICAL,
                      annotations={"summary": "High HTTP error rate detected"}),
            AlertRule(name="PaymentFailures", metric_name="korenet_payments_failed_total",
                      condition=">", threshold=10, duration_seconds=600,
                      severity=AlertSeverity.PAGE,
                      annotations={"summary": "Payment failures exceeding threshold"}),
            AlertRule(name="HighLatency", metric_name="korenet_http_request_duration_seconds",
                      condition=">", threshold=5.0, duration_seconds=120,
                      severity=AlertSeverity.WARNING,
                      annotations={"summary": "High API latency detected"}),
            AlertRule(name="ComplianceBlocked", metric_name="korenet_compliance_blocked_total",
                      condition=">", threshold=5, duration_seconds=3600,
                      severity=AlertSeverity.WARNING,
                      annotations={"summary": "Compliance blocking threshold exceeded"}),
            AlertRule(name="QueueBacklog", metric_name="korenet_queue_depth",
                      condition=">", threshold=1000, duration_seconds=300,
                      severity=AlertSeverity.CRITICAL,
                      annotations={"summary": "Message queue backlog growing"}),
            AlertRule(name="WebhookFailures", metric_name="korenet_webhook_failures_total",
                      condition=">", threshold=20, duration_seconds=600,
                      severity=AlertSeverity.WARNING,
                      annotations={"summary": "Webhook delivery failures high"}),
        ]
        for rule in alerts:
            self._alert_rules[rule.rule_id] = rule

    def _register_default_slos(self) -> None:
        """Register default SLO targets."""
        slos = [
            SLOTarget(name="API Availability", target_percentage=99.9, window_days=30),
            SLOTarget(name="Payment Success Rate", target_percentage=99.5, window_days=30),
            SLOTarget(name="Settlement Latency P99 < 30s", target_percentage=99.0, window_days=7),
            SLOTarget(name="Webhook Delivery Success", target_percentage=99.0, window_days=7),
        ]
        for slo in slos:
            self._slo_targets[slo.name] = slo

    def increment(self, metric_name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter metric."""
        if metric_name in self._metrics:
            self._metrics[metric_name].value += value
            self._metrics[metric_name].updated_at = datetime.now(timezone.utc).isoformat()
            if labels:
                self._metrics[metric_name].labels.update(labels)

    def set_gauge(self, metric_name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge metric."""
        if metric_name in self._metrics:
            self._metrics[metric_name].value = value
            self._metrics[metric_name].updated_at = datetime.now(timezone.utc).isoformat()
            if labels:
                self._metrics[metric_name].labels.update(labels)

    def observe(self, metric_name: str, value: float) -> None:
        """Observe a histogram value."""
        if metric_name in self._metrics:
            m = self._metrics[metric_name]
            m.value = value
            m.updated_at = datetime.now(timezone.utc).isoformat()

    def start_span(self, operation_name: str, trace_id: str = "",
                   parent_span_id: str = "", attributes: Optional[Dict[str, Any]] = None) -> TraceSpan:
        """Start a new trace span."""
        span = TraceSpan(
            trace_id=trace_id or uuid.uuid4().hex,
            operation_name=operation_name,
            parent_span_id=parent_span_id,
            start_time=time.time(),
            attributes=attributes or {},
        )
        self._active_spans[span.span_id] = span
        return span

    def end_span(self, span_id: str, status: str = "OK", attributes: Optional[Dict[str, Any]] = None) -> Optional[TraceSpan]:
        """End a trace span."""
        span = self._active_spans.pop(span_id, None)
        if not span:
            return None

        span.end_time = time.time()
        span.duration_ms = (span.end_time - span.start_time) * 1000
        span.status = status
        if attributes:
            span.attributes.update(attributes)

        self._traces.append(span)
        if len(self._traces) > 10000:
            self._traces = self._traces[-5000:]

        return span

    def get_metrics(self) -> List[PrometheusMetric]:
        """Get all metrics."""
        return list(self._metrics.values())

    def get_metrics_prometheus(self) -> str:
        """Export all metrics in Prometheus text format."""
        lines: List[str] = []
        for m in self._metrics.values():
            lines.append(m.to_prometheus())
        return "\n\n".join(lines) + "\n"

    def get_traces(self, limit: int = 100, operation: Optional[str] = None) -> List[TraceSpan]:
        """Get recent traces."""
        traces = self._traces
        if operation:
            traces = [t for t in traces if t.operation_name == operation]
        return traces[-limit:]

    def get_alert_rules(self) -> List[AlertRule]:
        """Get all alert rules."""
        return list(self._alert_rules.values())

    def evaluate_alerts(self) -> List[AlertRule]:
        """Evaluate all alert rules against current metrics."""
        now = datetime.now(timezone.utc).isoformat()
        firing: List[AlertRule] = []

        for rule in self._alert_rules.values():
            rule.last_evaluated = now
            metric = self._metrics.get(rule.metric_name)
            if not metric:
                continue

            triggered = False
            if rule.condition == ">" and metric.value > rule.threshold:
                triggered = True
            elif rule.condition == "<" and metric.value < rule.threshold:
                triggered = True
            elif rule.condition == ">=" and metric.value >= rule.threshold:
                triggered = True

            if triggered and rule.state != AlertState.FIRING:
                rule.state = AlertState.FIRING
                rule.fired_at = now
                firing.append(rule)
                self._alert_history.append({
                    "rule": rule.name,
                    "state": "FIRING",
                    "metric_value": metric.value,
                    "threshold": rule.threshold,
                    "timestamp": now,
                })
            elif not triggered and rule.state == AlertState.FIRING:
                rule.state = AlertState.RESOLVED
                rule.resolved_at = now
                self._alert_history.append({
                    "rule": rule.name,
                    "state": "RESOLVED",
                    "timestamp": now,
                })

        return firing

    def get_slo_status(self) -> List[SLOTarget]:
        """Get SLO status for all targets."""
        return list(self._slo_targets.values())

    def record_slo_request(self, slo_name: str, success: bool) -> None:
        """Record a request for SLO tracking."""
        slo = self._slo_targets.get(slo_name)
        if not slo:
            return
        slo.total_requests += 1
        if success:
            slo.successful_requests += 1
        if slo.total_requests > 0:
            slo.current_percentage = (slo.successful_requests / slo.total_requests) * 100
            slo.budget_remaining = slo.current_percentage - slo.target_percentage

    def generate_grafana_dashboard(self) -> Dict[str, Any]:
        """Generate Grafana dashboard JSON for KoreNet."""
        panels: List[Dict[str, Any]] = []
        y = 0

        # HTTP Request Rate panel
        panels.append({
            "id": 1, "type": "graph", "title": "HTTP Request Rate",
            "gridPos": {"h": 8, "w": 12, "x": 0, "y": y},
            "targets": [{"expr": "rate(korenet_http_requests_total[5m])", "legendFormat": "{{method}}"}],
        })
        panels.append({
            "id": 2, "type": "graph", "title": "HTTP Error Rate",
            "gridPos": {"h": 8, "w": 12, "x": 12, "y": y},
            "targets": [{"expr": "rate(korenet_http_errors_total[5m])", "legendFormat": "{{status}}"}],
        })
        y += 8

        # Payment panels
        panels.append({
            "id": 3, "type": "stat", "title": "Payments Processed",
            "gridPos": {"h": 4, "w": 6, "x": 0, "y": y},
            "targets": [{"expr": "korenet_payments_processed_total"}],
        })
        panels.append({
            "id": 4, "type": "stat", "title": "Payments Settled",
            "gridPos": {"h": 4, "w": 6, "x": 6, "y": y},
            "targets": [{"expr": "korenet_payments_settled_total"}],
        })
        panels.append({
            "id": 5, "type": "stat", "title": "Payments Failed",
            "gridPos": {"h": 4, "w": 6, "x": 12, "y": y},
            "targets": [{"expr": "korenet_payments_failed_total"}],
        })
        panels.append({
            "id": 6, "type": "gauge", "title": "Payment Success Rate",
            "gridPos": {"h": 4, "w": 6, "x": 18, "y": y},
            "targets": [{"expr": "korenet_payments_settled_total / korenet_payments_processed_total * 100"}],
        })
        y += 4

        # Latency panels
        panels.append({
            "id": 7, "type": "heatmap", "title": "API Latency Distribution",
            "gridPos": {"h": 8, "w": 12, "x": 0, "y": y},
            "targets": [{"expr": "korenet_http_request_duration_seconds"}],
        })
        panels.append({
            "id": 8, "type": "graph", "title": "Settlement Latency",
            "gridPos": {"h": 8, "w": 12, "x": 12, "y": y},
            "targets": [{"expr": "korenet_settlement_latency_seconds"}],
        })
        y += 8

        # Infrastructure panels
        panels.append({
            "id": 9, "type": "graph", "title": "Queue Depth",
            "gridPos": {"h": 6, "w": 8, "x": 0, "y": y},
            "targets": [{"expr": "korenet_queue_depth"}],
        })
        panels.append({
            "id": 10, "type": "graph", "title": "DB Connection Pool",
            "gridPos": {"h": 6, "w": 8, "x": 8, "y": y},
            "targets": [{"expr": "korenet_db_connection_pool_size"}],
        })
        panels.append({
            "id": 11, "type": "graph", "title": "Active Connections",
            "gridPos": {"h": 6, "w": 8, "x": 16, "y": y},
            "targets": [{"expr": "korenet_active_connections"}],
        })

        return {
            "dashboard": {
                "id": None,
                "uid": "korenet-main",
                "title": "KoreNet Financial Operations",
                "tags": ["korenet", "payments", "settlement"],
                "timezone": "utc",
                "refresh": "10s",
                "panels": panels,
            },
            "overwrite": True,
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Get dashboard data for the Kore Now dashboard."""
        firing = sum(1 for r in self._alert_rules.values() if r.state == AlertState.FIRING)
        return {
            "total_metrics": len(self._metrics),
            "total_traces": len(self._traces),
            "active_spans": len(self._active_spans),
            "alert_rules": len(self._alert_rules),
            "alerts_firing": firing,
            "slo_targets": len(self._slo_targets),
            "slo_in_budget": sum(1 for s in self._slo_targets.values() if s.current_percentage >= s.target_percentage),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
