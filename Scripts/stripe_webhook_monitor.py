#!/usr/bin/env python3
"""
KoreNet Stripe Webhook Monitoring and Alerting System
Real-time monitoring, metrics collection, and alert management
Version: 7.7.7
"""

import json
import time
import requests
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from collections import deque
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class HealthCheckResult:
    """Health check execution result"""

    endpoint: str
    status: str  # healthy, degraded, unhealthy
    response_time_ms: int
    status_code: Optional[int] = None
    error: Optional[str] = None
    timestamp: str = None

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


@dataclass
class MetricSample:
    """Individual metric sample"""

    metric_name: str
    value: float
    timestamp: str
    labels: Optional[Dict[str, str]] = None

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


@dataclass
class Alert:
    """Alert notification"""

    alert_id: str
    severity: str  # info, warning, critical
    title: str
    message: str
    environment: str
    triggered_at: str
    resolved_at: Optional[str] = None
    metadata: Optional[Dict] = None


class WebhookMonitor:
    """
    Real-time monitoring and alerting for Stripe webhooks
    """

    def __init__(self, config: Dict):
        self.config = config
        self.metrics_buffer = deque(maxlen=1000)
        self.alerts: List[Alert] = []
        self.health_checks: Dict[str, deque] = {}
        self.monitoring_enabled = True

    def check_endpoint_health(
        self, endpoint: str, timeout: int = 5
    ) -> HealthCheckResult:
        """Execute health check on webhook endpoint"""
        start_time = time.time()

        try:
            response = requests.get(endpoint, timeout=timeout)
            response_time_ms = int((time.time() - start_time) * 1000)

            if response.status_code == 200:
                status = "healthy"
            elif 200 <= response.status_code < 300:
                status = "healthy"
            elif 500 <= response.status_code < 600:
                status = "unhealthy"
            else:
                status = "degraded"

            return HealthCheckResult(
                endpoint=endpoint,
                status=status,
                response_time_ms=response_time_ms,
                status_code=response.status_code,
            )

        except requests.exceptions.Timeout:
            response_time_ms = timeout * 1000
            return HealthCheckResult(
                endpoint=endpoint,
                status="unhealthy",
                response_time_ms=response_time_ms,
                error="Request timeout",
            )
        except Exception as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            return HealthCheckResult(
                endpoint=endpoint,
                status="unhealthy",
                response_time_ms=response_time_ms,
                error=str(e),
            )

    def collect_metrics(self, environment: str) -> Dict:
        """Collect current monitoring metrics"""
        env_config = self.config.get("environments", {}).get(environment, {})
        endpoint = env_config.get("endpoint", "")

        health_check = self.check_endpoint_health(
            endpoint + "/health" if "/health" not in endpoint else endpoint
        )

        if environment not in self.health_checks:
            self.health_checks[environment] = deque(maxlen=100)
        self.health_checks[environment].append(health_check)

        recent_checks = list(self.health_checks[environment])
        healthy_checks = sum(1 for c in recent_checks if c.status == "healthy")
        total_checks = len(recent_checks)
        availability = (healthy_checks / total_checks * 100) if total_checks > 0 else 0

        avg_response_time = (
            sum(c.response_time_ms for c in recent_checks) / total_checks
            if total_checks > 0
            else 0
        )

        metrics = {
            "environment": environment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "health_status": health_check.status,
            "response_time_ms": health_check.response_time_ms,
            "avg_response_time_ms": int(avg_response_time),
            "availability_percent": round(availability, 2),
            "total_checks": total_checks,
            "healthy_checks": healthy_checks,
        }

        for metric_name, value in metrics.items():
            if isinstance(value, (int, float)):
                sample = MetricSample(
                    metric_name=metric_name,
                    value=float(value),
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    labels={"environment": environment},
                )
                self.metrics_buffer.append(sample)

        return metrics

    def evaluate_alert_rules(self, metrics: Dict, environment: str) -> List[Alert]:
        """Evaluate metrics against alert rules"""
        alerts = []
        monitoring_config = (
            self.config.get("environments", {})
            .get(environment, {})
            .get("monitoring", {})
        )

        if not monitoring_config.get("enabled"):
            return alerts

        error_threshold = monitoring_config.get("error_threshold_percent", 5)
        availability = metrics.get("availability_percent", 100)
        error_rate = 100 - availability

        if error_rate > error_threshold:
            alert = Alert(
                alert_id=f"alert-{environment}-error-rate-{int(time.time())}",
                severity="critical",
                title=f"High Error Rate in {environment}",
                message=f"Error rate ({error_rate:.2f}%) exceeds threshold ({error_threshold}%)",
                environment=environment,
                triggered_at=datetime.now(timezone.utc).isoformat(),
                metadata={"error_rate": error_rate, "threshold": error_threshold},
            )
            alerts.append(alert)
            logger.warning(f"Alert triggered: {alert.title}")

        latency_threshold = monitoring_config.get("latency_threshold_ms", 2000)
        response_time = metrics.get("response_time_ms", 0)

        if response_time > latency_threshold:
            alert = Alert(
                alert_id=f"alert-{environment}-latency-{int(time.time())}",
                severity="warning",
                title=f"High Latency in {environment}",
                message=f"Response time ({response_time}ms) exceeds threshold ({latency_threshold}ms)",
                environment=environment,
                triggered_at=datetime.now(timezone.utc).isoformat(),
                metadata={
                    "response_time_ms": response_time,
                    "threshold_ms": latency_threshold,
                },
            )
            alerts.append(alert)
            logger.warning(f"Alert triggered: {alert.title}")

        health_status = metrics.get("health_status", "unknown")
        if health_status == "unhealthy":
            alert = Alert(
                alert_id=f"alert-{environment}-unhealthy-{int(time.time())}",
                severity="critical",
                title=f"Webhook Endpoint Unhealthy in {environment}",
                message=f"Health check failed for {environment} environment",
                environment=environment,
                triggered_at=datetime.now(timezone.utc).isoformat(),
                metadata={"health_status": health_status},
            )
            alerts.append(alert)
            logger.error(f"Alert triggered: {alert.title}")

        return alerts

    def send_alert_notification(self, alert: Alert) -> bool:
        """Send alert notification to configured webhook"""
        monitoring_config = (
            self.config.get("environments", {})
            .get(alert.environment, {})
            .get("monitoring", {})
        )
        alert_webhook = monitoring_config.get("alert_webhook")

        if not alert_webhook:
            logger.warning(f"No alert webhook configured for {alert.environment}")
            return False

        color_map = {"info": "#36a64f", "warning": "#ff9900", "critical": "#ff0000"}
        color = color_map.get(alert.severity, "#808080")

        payload = {
            "text": f"🚨 KoreNet Stripe Webhook Alert",
            "attachments": [
                {
                    "color": color,
                    "title": alert.title,
                    "text": alert.message,
                    "fields": [
                        {
                            "title": "Environment",
                            "value": alert.environment,
                            "short": True,
                        },
                        {
                            "title": "Severity",
                            "value": alert.severity.upper(),
                            "short": True,
                        },
                        {"title": "Alert ID", "value": alert.alert_id, "short": True},
                        {
                            "title": "Triggered At",
                            "value": alert.triggered_at,
                            "short": True,
                        },
                    ],
                    "footer": "KoreNet Webhook Monitor",
                    "ts": int(time.time()),
                }
            ],
        }

        if alert.metadata:
            for key, value in alert.metadata.items():
                payload["attachments"][0]["fields"].append(
                    {
                        "title": key.replace("_", " ").title(),
                        "value": str(value),
                        "short": True,
                    }
                )

        try:
            response = requests.post(alert_webhook, json=payload, timeout=10)
            response.raise_for_status()
            logger.info(f"Alert notification sent for {alert.alert_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to send alert notification: {e}")
            return False

    def monitor_environment(self, environment: str):
        """Monitor a single environment"""
        logger.info(f"Monitoring {environment} environment...")

        metrics = self.collect_metrics(environment)

        logger.info(
            f"[{environment}] Health: {metrics['health_status']}, "
            f"Response Time: {metrics['response_time_ms']}ms, "
            f"Availability: {metrics['availability_percent']}%"
        )

        new_alerts = self.evaluate_alert_rules(metrics, environment)

        for alert in new_alerts:
            self.alerts.append(alert)
            self.send_alert_notification(alert)

        return metrics

    def monitor_all_environments(self):
        """Monitor all enabled environments"""
        results = {}

        environments = self.config.get("environments", {})
        for env_name, env_config in environments.items():
            if env_config.get("enabled", True):
                try:
                    results[env_name] = self.monitor_environment(env_name)
                except Exception as e:
                    logger.error(f"Error monitoring {env_name}: {e}")
                    results[env_name] = {"error": str(e)}

        return results

    def continuous_monitoring(self, interval_seconds: int = 60):
        """Run continuous monitoring loop"""
        logger.info(f"Starting continuous monitoring (interval: {interval_seconds}s)")

        try:
            while self.monitoring_enabled:
                self.monitor_all_environments()
                time.sleep(interval_seconds)
        except KeyboardInterrupt:
            logger.info("Monitoring stopped by user")
        except Exception as e:
            logger.error(f"Monitoring error: {e}")

    def get_metrics_summary(
        self, environment: Optional[str] = None, time_range_minutes: int = 60
    ) -> Dict:
        """Get metrics summary for time range"""
        cutoff_time = datetime.now(timezone.utc) - timedelta(minutes=time_range_minutes)

        relevant_metrics = [
            m
            for m in self.metrics_buffer
            if datetime.fromisoformat(m.timestamp) >= cutoff_time
        ]

        if environment:
            relevant_metrics = [
                m
                for m in relevant_metrics
                if m.labels and m.labels.get("environment") == environment
            ]

        summary = {
            "time_range_minutes": time_range_minutes,
            "total_samples": len(relevant_metrics),
            "metrics": {},
        }

        metrics_by_name = {}
        for metric in relevant_metrics:
            if metric.metric_name not in metrics_by_name:
                metrics_by_name[metric.metric_name] = []
            metrics_by_name[metric.metric_name].append(metric.value)

        for metric_name, values in metrics_by_name.items():
            if values:
                summary["metrics"][metric_name] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values),
                    "latest": values[-1],
                }

        return summary

    def get_active_alerts(self) -> List[Alert]:
        """Get currently active (unresolved) alerts"""
        return [alert for alert in self.alerts if not alert.resolved_at]

    def resolve_alert(self, alert_id: str):
        """Mark an alert as resolved"""
        for alert in self.alerts:
            if alert.alert_id == alert_id and not alert.resolved_at:
                alert.resolved_at = datetime.now(timezone.utc).isoformat()
                logger.info(f"Alert {alert_id} resolved")
                return True
        return False

    def generate_monitoring_report(self, output_path: str):
        """Generate comprehensive monitoring report"""
        report = {
            "report_type": "Stripe Webhook Monitoring Report",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "monitoring_enabled": self.monitoring_enabled,
            "environments": {},
            "alerts": {
                "total": len(self.alerts),
                "active": len(self.get_active_alerts()),
                "by_severity": {
                    "critical": sum(1 for a in self.alerts if a.severity == "critical"),
                    "warning": sum(1 for a in self.alerts if a.severity == "warning"),
                    "info": sum(1 for a in self.alerts if a.severity == "info"),
                },
                "recent_alerts": [asdict(a) for a in self.alerts[-10:]],
            },
            "metrics_summary": {},
        }

        for env_name in self.config.get("environments", {}).keys():
            if env_name in self.health_checks:
                recent_checks = list(self.health_checks[env_name])
                report["environments"][env_name] = {
                    "total_health_checks": len(recent_checks),
                    "latest_status": (
                        recent_checks[-1].status if recent_checks else "unknown"
                    ),
                    "metrics": self.get_metrics_summary(
                        env_name, time_range_minutes=60
                    ),
                }

        report["metrics_summary"] = self.get_metrics_summary(time_range_minutes=60)

        with open(output_path, "w") as f:
            json.dump(report, f, indent=2)

        logger.info(f"Monitoring report generated: {output_path}")
        return report


def main():
    """Example monitoring usage"""
    config_path = "stripe_korevault_integration.json"
    try:
        with open(config_path, "r") as f:
            full_config = json.load(f)
            config = full_config.get("stripe_korevault_integration", {})
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        return

    monitor = WebhookMonitor(config)

    logger.info("Running monitoring cycle...")
    results = monitor.monitor_all_environments()

    print(f"\n{'='*80}")
    print("Monitoring Results")
    print(f"{'='*80}\n")

    for env_name, metrics in results.items():
        if "error" in metrics:
            print(f"❌ {env_name}: {metrics['error']}")
        else:
            status_icon = "✅" if metrics["health_status"] == "healthy" else "⚠️"
            print(f"{status_icon} {env_name}:")
            print(f"   Health: {metrics['health_status']}")
            print(f"   Response Time: {metrics['response_time_ms']}ms")
            print(f"   Availability: {metrics['availability_percent']}%")

    active_alerts = monitor.get_active_alerts()
    if active_alerts:
        print(f"\n🚨 Active Alerts: {len(active_alerts)}")
        for alert in active_alerts:
            print(f"   • [{alert.severity.upper()}] {alert.title}")
    else:
        print("\n✅ No active alerts")

    monitor.generate_monitoring_report("monitoring_report.json")


if __name__ == "__main__":
    main()
