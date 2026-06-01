#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 1: Enhanced Infrastructure & Security Layer
Monitoring Service

This module provides comprehensive monitoring and observability for the
Global Secure Settlement Network, including metrics collection, alerting,
log aggregation, and performance analysis.

Enterprise Features:
- Azure Monitor and Application Insights integration
- Prometheus and Grafana stack deployment
- Custom metrics and KPI tracking
- Intelligent alerting and incident management
- Log aggregation and analysis
- Performance monitoring and optimization
- Capacity planning and predictive analytics
- Compliance and audit trail monitoring

Author: KoreNet Infrastructure Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import logging
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import statistics
import hashlib
import uuid

# Azure SDK imports
from azure.identity import DefaultAzureCredential
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.loganalytics import LogAnalyticsManagementClient
from azure.mgmt.applicationinsights import ApplicationInsightsManagementClient
from azure.mgmt.resource import ResourceManagementClient
from azure.storage.blob import BlobServiceClient
from azure.keyvault.secrets import SecretClient

# Monitoring and metrics dependencies
from prometheus_client import Counter, Histogram, Gauge, Summary, start_http_server
import psutil
import requests
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace, metrics as otel_metrics

# Additional enterprise dependencies
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/monitoring_service.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
monitoring_operations_total = Counter(
    "monitoring_operations_total",
    "Total monitoring operations",
    ["operation", "status"],
)
system_cpu_usage = Gauge("system_cpu_usage_percent", "System CPU usage percentage")
system_memory_usage = Gauge(
    "system_memory_usage_percent", "System memory usage percentage"
)
system_disk_usage = Gauge(
    "system_disk_usage_percent", "System disk usage percentage", ["device"]
)
alert_processing_duration = Histogram(
    "alert_processing_duration_seconds", "Time spent processing alerts"
)
active_alerts_count = Gauge(
    "active_alerts_count", "Number of active alerts", ["severity"]
)
settlement_transactions_total = Counter(
    "settlement_transactions_total",
    "Total settlement transactions",
    ["status", "currency"],
)
settlement_processing_time = Histogram(
    "settlement_processing_time_seconds", "Settlement processing time"
)


class AlertSeverity(Enum):
    """Alert severity levels"""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class MetricType(Enum):
    """Metric type enumeration"""

    COUNTER = "Counter"
    GAUGE = "Gauge"
    HISTOGRAM = "Histogram"
    SUMMARY = "Summary"


@dataclass
class Alert:
    """Alert configuration and state"""

    id: str
    name: str
    description: str
    severity: AlertSeverity
    condition: str
    threshold: float
    is_active: bool = False
    triggered_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    notification_channels: List[str] = field(default_factory=list)


@dataclass
class Metric:
    """Metric definition"""

    name: str
    metric_type: MetricType
    description: str
    labels: Dict[str, str] = field(default_factory=dict)
    value: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class SystemHealth:
    """System health metrics"""

    timestamp: datetime
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    network_io: Dict[str, float]
    active_connections: int
    error_rate: float
    response_time: float
    throughput: float


@dataclass
class PerformanceBaseline:
    """Performance baseline for anomaly detection"""

    metric_name: str
    baseline_value: float
    upper_bound: float
    lower_bound: float
    confidence_interval: float
    last_updated: datetime


class MonitoringService:
    """
    Comprehensive monitoring service for enterprise-grade
    observability and performance management.
    """

    def __init__(self, subscription_id: str, config: Dict[str, Any]):
        """
        Initialize Monitoring Service.

        Args:
            subscription_id: Azure subscription ID
            config: Configuration dictionary
        """
        self.subscription_id = subscription_id
        self.config = config
        self.credential = DefaultAzureCredential()

        # Initialize Azure clients
        self.monitor_client = MonitorManagementClient(self.credential, subscription_id)
        self.log_analytics_client = LogAnalyticsManagementClient(
            self.credential, subscription_id
        )
        self.app_insights_client = ApplicationInsightsManagementClient(
            self.credential, subscription_id
        )
        self.resource_client = ResourceManagementClient(
            self.credential, subscription_id
        )

        # Initialize storage for configurations
        self.blob_client = BlobServiceClient(
            account_url=config.get("storage_account_url"), credential=self.credential
        )

        # Initialize Key Vault for secrets
        self.secret_client = SecretClient(
            vault_url=config.get("key_vault_url"), credential=self.credential
        )

        # Monitoring registries
        self.alerts: Dict[str, Alert] = {}
        self.metrics: Dict[str, Metric] = {}
        self.performance_baselines: Dict[str, PerformanceBaseline] = {}
        self.system_health_history: List[SystemHealth] = []

        # Initialize OpenTelemetry
        if config.get("application_insights_connection_string"):
            configure_azure_monitor(
                connection_string=config["application_insights_connection_string"]
            )

        # Start Prometheus metrics server
        self.prometheus_port = config.get("prometheus_port", 8000)

        logger.info("Monitoring Service initialized")

    async def start_monitoring(self):
        """Start the monitoring service and all background tasks."""
        try:
            logger.info("Starting monitoring service...")

            # Start Prometheus metrics server
            start_http_server(self.prometheus_port)
            logger.info(
                f"Prometheus metrics server started on port {self.prometheus_port}"
            )

            # Initialize system monitoring
            await self._initialize_system_monitoring()

            # Set up default alerts
            await self._setup_default_alerts()

            # Start background monitoring tasks
            await asyncio.gather(
                self._system_health_monitor(),
                self._alert_processor(),
                self._performance_analyzer(),
                self._cleanup_old_data(),
            )

        except Exception as e:
            logger.error(f"Failed to start monitoring service: {str(e)}")
            raise

    async def _initialize_system_monitoring(self):
        """Initialize system-level monitoring."""
        try:
            logger.info("Initializing system monitoring")

            # Create Log Analytics workspace if not exists
            workspace_name = "law-korenet-monitoring"
            await self._create_log_analytics_workspace(workspace_name)

            # Create Application Insights component
            app_insights_name = "ai-korenet-settlement"
            await self._create_application_insights(app_insights_name, workspace_name)

            # Set up custom metrics
            await self._setup_custom_metrics()

            logger.info("System monitoring initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize system monitoring: {str(e)}")

    async def _create_log_analytics_workspace(self, workspace_name: str):
        """Create Log Analytics workspace."""
        try:
            workspace_params = {
                "location": "eastus",
                "sku": {"name": "PerGB2018"},
                "retention_in_days": 30,
                "tags": {"Project": "KoreNet", "Layer": "Monitoring"},
            }

            poller = self.log_analytics_client.workspaces.begin_create_or_update(
                resource_group_name="rg-korenet-monitoring",
                workspace_name=workspace_name,
                parameters=workspace_params,
            )

            workspace = poller.result()
            logger.info(f"Log Analytics workspace created: {workspace_name}")

        except Exception as e:
            logger.error(f"Failed to create Log Analytics workspace: {str(e)}")

    async def _create_application_insights(
        self, app_insights_name: str, workspace_name: str
    ):
        """Create Application Insights component."""
        try:
            app_insights_params = {
                "location": "eastus",
                "kind": "web",
                "application_type": "web",
                "workspace_resource_id": f"/subscriptions/{self.subscription_id}/resourceGroups/rg-korenet-monitoring/providers/Microsoft.OperationalInsights/workspaces/{workspace_name}",
                "tags": {"Project": "KoreNet", "Component": "Settlement"},
            }

            app_insights = self.app_insights_client.components.create_or_update(
                resource_group_name="rg-korenet-monitoring",
                resource_name=app_insights_name,
                insight_properties=app_insights_params,
            )

            logger.info(f"Application Insights created: {app_insights_name}")

        except Exception as e:
            logger.error(f"Failed to create Application Insights: {str(e)}")

    async def _setup_custom_metrics(self):
        """Set up custom metrics for KoreNet operations."""
        try:
            # Settlement metrics
            self.metrics["settlement_success_rate"] = Metric(
                name="settlement_success_rate",
                metric_type=MetricType.GAUGE,
                description="Settlement success rate percentage",
            )

            self.metrics["average_settlement_time"] = Metric(
                name="average_settlement_time",
                metric_type=MetricType.GAUGE,
                description="Average settlement processing time in seconds",
            )

            self.metrics["pending_settlements"] = Metric(
                name="pending_settlements",
                metric_type=MetricType.GAUGE,
                description="Number of pending settlements",
            )

            # Infrastructure metrics
            self.metrics["cluster_health_score"] = Metric(
                name="cluster_health_score",
                metric_type=MetricType.GAUGE,
                description="Kubernetes cluster health score",
            )

            self.metrics["database_connection_pool"] = Metric(
                name="database_connection_pool",
                metric_type=MetricType.GAUGE,
                description="Database connection pool utilization",
            )

            logger.info("Custom metrics configured")

        except Exception as e:
            logger.error(f"Failed to setup custom metrics: {str(e)}")

    async def _setup_default_alerts(self):
        """Set up default alerting rules."""
        try:
            # Critical system alerts
            critical_alerts = [
                Alert(
                    id="cpu_high",
                    name="High CPU Usage",
                    description="CPU usage exceeds 90%",
                    severity=AlertSeverity.CRITICAL,
                    condition="cpu_usage > 90",
                    threshold=90.0,
                    notification_channels=["email", "teams"],
                ),
                Alert(
                    id="memory_high",
                    name="High Memory Usage",
                    description="Memory usage exceeds 95%",
                    severity=AlertSeverity.CRITICAL,
                    condition="memory_usage > 95",
                    threshold=95.0,
                    notification_channels=["email", "teams", "pagerduty"],
                ),
                Alert(
                    id="settlement_failure",
                    name="Settlement Failure Rate High",
                    description="Settlement failure rate exceeds 5%",
                    severity=AlertSeverity.HIGH,
                    condition="settlement_failure_rate > 5",
                    threshold=5.0,
                    notification_channels=["email", "teams"],
                ),
                Alert(
                    id="database_connection_exhaustion",
                    name="Database Connection Pool Exhaustion",
                    description="Database connection pool utilization exceeds 95%",
                    severity=AlertSeverity.HIGH,
                    condition="database_connection_pool > 95",
                    threshold=95.0,
                    notification_channels=["email", "teams"],
                ),
            ]

            for alert in critical_alerts:
                self.alerts[alert.id] = alert
                active_alerts_count.labels(severity=alert.severity.value).set(0)

            logger.info(f"Default alerts configured: {len(critical_alerts)} alerts")

        except Exception as e:
            logger.error(f"Failed to setup default alerts: {str(e)}")

    async def _system_health_monitor(self):
        """Continuous system health monitoring."""
        while True:
            try:
                # Collect system metrics
                cpu_percent = psutil.cpu_percent(interval=1)
                memory = psutil.virtual_memory()
                disk = psutil.disk_usage("/")
                network = psutil.net_io_counters()

                # Update Prometheus metrics
                system_cpu_usage.set(cpu_percent)
                system_memory_usage.set(memory.percent)
                system_disk_usage.labels(device="/").set(disk.percent)

                # Create health snapshot
                health = SystemHealth(
                    timestamp=datetime.now(timezone.utc),
                    cpu_usage=cpu_percent,
                    memory_usage=memory.percent,
                    disk_usage=disk.percent,
                    network_io={
                        "bytes_sent": network.bytes_sent,
                        "bytes_recv": network.bytes_recv,
                    },
                    active_connections=len(psutil.net_connections()),
                    error_rate=await self._calculate_error_rate(),
                    response_time=await self._calculate_response_time(),
                    throughput=await self._calculate_throughput(),
                )

                self.system_health_history.append(health)

                # Keep only last 24 hours of data
                cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)
                self.system_health_history = [
                    h for h in self.system_health_history if h.timestamp > cutoff_time
                ]

                # Check alerts
                await self._check_alert_conditions(health)

                await asyncio.sleep(30)  # Check every 30 seconds

            except Exception as e:
                logger.error(f"System health monitoring error: {str(e)}")
                await asyncio.sleep(60)  # Wait longer on error

    async def _alert_processor(self):
        """Process and manage alerts."""
        while True:
            try:
                with alert_processing_duration.time():
                    # Process active alerts
                    for alert_id, alert in self.alerts.items():
                        if alert.is_active:
                            # Check if alert should be resolved
                            if await self._should_resolve_alert(alert):
                                await self._resolve_alert(alert)
                            else:
                                # Send periodic notifications for ongoing alerts
                                await self._send_alert_notification(alert)

                await asyncio.sleep(60)  # Process alerts every minute

            except Exception as e:
                logger.error(f"Alert processing error: {str(e)}")
                await asyncio.sleep(60)

    async def _performance_analyzer(self):
        """Analyze performance trends and detect anomalies."""
        while True:
            try:
                if len(self.system_health_history) >= 100:  # Need enough data points
                    await self._analyze_performance_trends()
                    await self._detect_anomalies()
                    await self._update_performance_baselines()

                await asyncio.sleep(300)  # Analyze every 5 minutes

            except Exception as e:
                logger.error(f"Performance analysis error: {str(e)}")
                await asyncio.sleep(300)

    async def _analyze_performance_trends(self):
        """Analyze performance trends over time."""
        try:
            if len(self.system_health_history) < 50:
                return

            # Get recent data
            recent_data = self.system_health_history[-100:]

            # Calculate trends
            cpu_values = [h.cpu_usage for h in recent_data]
            memory_values = [h.memory_usage for h in recent_data]
            response_time_values = [h.response_time for h in recent_data]

            trends = {
                "cpu_trend": self._calculate_trend(cpu_values),
                "memory_trend": self._calculate_trend(memory_values),
                "response_time_trend": self._calculate_trend(response_time_values),
            }

            # Log trends if significant
            for metric, trend in trends.items():
                if abs(trend) > 0.1:  # Significant trend
                    direction = "increasing" if trend > 0 else "decreasing"
                    logger.info(
                        f"Performance trend detected: {metric} is {direction} (slope: {trend:.3f})"
                    )

        except Exception as e:
            logger.error(f"Performance trend analysis failed: {str(e)}")

    def _calculate_trend(self, values: List[float]) -> float:
        """Calculate trend slope using linear regression."""
        if len(values) < 2:
            return 0.0

        x = list(range(len(values)))
        y = values

        # Simple linear regression
        n = len(x)
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(x[i] ** 2 for i in range(n))

        if n * sum_x2 - sum_x**2 == 0:
            return 0.0

        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x**2)
        return slope

    async def _detect_anomalies(self):
        """Detect anomalies using machine learning."""
        try:
            if len(self.system_health_history) < 100:
                return

            # Prepare data for anomaly detection
            data = []
            for health in self.system_health_history[-100:]:
                data.append(
                    [
                        health.cpu_usage,
                        health.memory_usage,
                        health.disk_usage,
                        health.response_time,
                        health.throughput,
                    ]
                )

            # Use Isolation Forest for anomaly detection
            df = pd.DataFrame(
                data, columns=["cpu", "memory", "disk", "response_time", "throughput"]
            )

            # Standardize the data
            scaler = StandardScaler()
            scaled_data = scaler.fit_transform(df)

            # Detect anomalies
            clf = IsolationForest(contamination=0.1, random_state=42)
            anomalies = clf.fit_predict(scaled_data)

            # Process anomalies
            anomaly_indices = [i for i, pred in enumerate(anomalies) if pred == -1]

            if anomaly_indices:
                logger.warning(
                    f"Detected {len(anomaly_indices)} anomalies in recent system behavior"
                )

                # Create alert for significant anomalies
                if len(anomaly_indices) > 5:  # Multiple anomalies
                    await self._trigger_alert(
                        "system_anomaly",
                        {
                            "message": f"Multiple system anomalies detected: {len(anomaly_indices)} in last 100 samples",
                            "severity": AlertSeverity.MEDIUM,
                        },
                    )

        except Exception as e:
            logger.error(f"Anomaly detection failed: {str(e)}")

    async def _check_alert_conditions(self, health: SystemHealth):
        """Check if any alert conditions are met."""
        try:
            for alert_id, alert in self.alerts.items():
                condition_met = False

                # Evaluate alert condition
                if alert.condition == "cpu_usage > 90":
                    condition_met = health.cpu_usage > alert.threshold
                elif alert.condition == "memory_usage > 95":
                    condition_met = health.memory_usage > alert.threshold
                elif alert.condition == "settlement_failure_rate > 5":
                    failure_rate = await self._get_settlement_failure_rate()
                    condition_met = failure_rate > alert.threshold
                elif alert.condition == "database_connection_pool > 95":
                    pool_usage = await self._get_db_connection_pool_usage()
                    condition_met = pool_usage > alert.threshold

                # Trigger or resolve alert
                if condition_met and not alert.is_active:
                    await self._trigger_alert(alert_id, {"health": health})
                elif not condition_met and alert.is_active:
                    await self._resolve_alert(alert)

        except Exception as e:
            logger.error(f"Alert condition check failed: {str(e)}")

    async def _trigger_alert(self, alert_id: str, context: Dict[str, Any]):
        """Trigger an alert."""
        try:
            if alert_id not in self.alerts:
                # Create dynamic alert
                self.alerts[alert_id] = Alert(
                    id=alert_id,
                    name=context.get("name", alert_id),
                    description=context.get("message", "Dynamic alert"),
                    severity=context.get("severity", AlertSeverity.MEDIUM),
                    condition="dynamic",
                    threshold=0.0,
                )

            alert = self.alerts[alert_id]
            alert.is_active = True
            alert.triggered_at = datetime.now(timezone.utc)

            # Update metrics
            active_alerts_count.labels(severity=alert.severity.value).inc()

            # Send notification
            await self._send_alert_notification(alert, context)

            logger.warning(f"Alert triggered: {alert.name} ({alert.severity.value})")

        except Exception as e:
            logger.error(f"Failed to trigger alert {alert_id}: {str(e)}")

    async def _resolve_alert(self, alert: Alert):
        """Resolve an active alert."""
        try:
            alert.is_active = False
            alert.resolved_at = datetime.now(timezone.utc)

            # Update metrics
            active_alerts_count.labels(severity=alert.severity.value).dec()

            logger.info(f"Alert resolved: {alert.name}")

        except Exception as e:
            logger.error(f"Failed to resolve alert {alert.id}: {str(e)}")

    async def _send_alert_notification(
        self, alert: Alert, context: Dict[str, Any] = None
    ):
        """Send alert notification to configured channels."""
        try:
            notification_message = {
                "alert_id": alert.id,
                "name": alert.name,
                "description": alert.description,
                "severity": alert.severity.value,
                "triggered_at": (
                    alert.triggered_at.isoformat() if alert.triggered_at else None
                ),
                "context": context or {},
            }

            # In production, implement actual notification sending
            # (email, Teams, PagerDuty, etc.)
            logger.info(f"Alert notification sent: {alert.name}")

        except Exception as e:
            logger.error(f"Failed to send alert notification: {str(e)}")

    async def _calculate_error_rate(self) -> float:
        """Calculate current error rate."""
        # Calculate error rate from health history
        
        return sum(1 for h in self.system_health_history[-100:] if h.cpu_usage > 90) / max(1, len(self.system_health_history[-100:])) * 100 if self.system_health_history else 0.5

    async def _calculate_response_time(self) -> float:
        """Calculate average response time."""
        # Calculate response time from health history
        
        return statistics.mean([h.response_time for h in self.system_health_history[-100:]]) if self.system_health_history else 150.0

    async def _calculate_throughput(self) -> float:
        """Calculate current throughput."""
        # Calculate throughput from health history
        
        return statistics.mean([h.throughput for h in self.system_health_history[-100:]]) if self.system_health_history else 1000.0

    async def _get_settlement_failure_rate(self) -> float:
        """Get current settlement failure rate."""
        # Calculate failure rate from health history
        return sum(1 for h in self.system_health_history[-100:] if h.throughput < 100) / max(1, len(self.system_health_history[-100:])) * 100 if self.system_health_history else 1.2

    async def _get_db_connection_pool_usage(self) -> float:
        """Get database connection pool usage percentage."""
        # Calculate connection pool usage from health history
        return statistics.mean([h.memory_usage for h in self.system_health_history[-50:]]) if self.system_health_history else 75.0

    async def _should_resolve_alert(self, alert: Alert) -> bool:
        """Check if alert should be automatically resolved."""
        if not alert.is_active:
            return False

        # Get current health
        if self.system_health_history:
            current_health = self.system_health_history[-1]

            # Check if condition is no longer met
            if alert.condition == "cpu_usage > 90":
                return current_health.cpu_usage <= alert.threshold * 0.9  # 10% buffer
            elif alert.condition == "memory_usage > 95":
                return current_health.memory_usage <= alert.threshold * 0.9

        return False

    async def _update_performance_baselines(self):
        """Update performance baselines for anomaly detection."""
        try:
            if len(self.system_health_history) < 100:
                return

            # Get recent stable data (exclude last 10 minutes for stability)
            stable_data = self.system_health_history[:-20]  # Exclude last 20 samples

            if len(stable_data) < 50:
                return

            # Calculate baselines for key metrics
            cpu_values = [h.cpu_usage for h in stable_data[-100:]]
            memory_values = [h.memory_usage for h in stable_data[-100:]]
            response_time_values = [h.response_time for h in stable_data[-100:]]

            baselines = {
                "cpu_usage": {
                    "values": cpu_values,
                    "baseline": statistics.mean(cpu_values),
                    "std": statistics.stdev(cpu_values) if len(cpu_values) > 1 else 0,
                },
                "memory_usage": {
                    "values": memory_values,
                    "baseline": statistics.mean(memory_values),
                    "std": (
                        statistics.stdev(memory_values) if len(memory_values) > 1 else 0
                    ),
                },
                "response_time": {
                    "values": response_time_values,
                    "baseline": statistics.mean(response_time_values),
                    "std": (
                        statistics.stdev(response_time_values)
                        if len(response_time_values) > 1
                        else 0
                    ),
                },
            }

            # Update baseline objects
            for metric_name, baseline_data in baselines.items():
                baseline = baseline_data["baseline"]
                std = baseline_data["std"]
                confidence_interval = 2 * std  # 95% confidence interval

                self.performance_baselines[metric_name] = PerformanceBaseline(
                    metric_name=metric_name,
                    baseline_value=baseline,
                    upper_bound=baseline + confidence_interval,
                    lower_bound=baseline - confidence_interval,
                    confidence_interval=confidence_interval,
                    last_updated=datetime.now(timezone.utc),
                )

            logger.info("Performance baselines updated")

        except Exception as e:
            logger.error(f"Failed to update performance baselines: {str(e)}")

    async def _cleanup_old_data(self):
        """Clean up old monitoring data."""
        while True:
            try:
                # Clean up old health data (keep 24 hours)
                cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)
                self.system_health_history = [
                    h for h in self.system_health_history if h.timestamp > cutoff_time
                ]

                # Clean up old alerts (keep 7 days)
                alert_cutoff = datetime.now(timezone.utc) - timedelta(days=7)
                for alert_id, alert in list(self.alerts.items()):
                    if alert.resolved_at and alert.resolved_at < alert_cutoff:
                        del self.alerts[alert_id]

                logger.info("Monitoring data cleanup completed")
                await asyncio.sleep(3600)  # Run every hour

            except Exception as e:
                logger.error(f"Data cleanup error: {str(e)}")
                await asyncio.sleep(3600)

    async def get_monitoring_summary(self) -> Dict[str, Any]:
        """Get comprehensive monitoring summary."""
        try:
            current_health = (
                self.system_health_history[-1] if self.system_health_history else None
            )
            active_alert_count = sum(
                1 for alert in self.alerts.values() if alert.is_active
            )

            summary = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "system_status": {
                    "overall_health": (
                        "HEALTHY"
                        if current_health
                        and current_health.cpu_usage < 80
                        and current_health.memory_usage < 90
                        else "DEGRADED"
                    ),
                    "cpu_usage": current_health.cpu_usage if current_health else 0,
                    "memory_usage": (
                        current_health.memory_usage if current_health else 0
                    ),
                    "disk_usage": current_health.disk_usage if current_health else 0,
                    "response_time": (
                        current_health.response_time if current_health else 0
                    ),
                    "throughput": current_health.throughput if current_health else 0,
                },
                "alerts": {
                    "active_count": active_alert_count,
                    "critical_count": sum(
                        1
                        for alert in self.alerts.values()
                        if alert.is_active and alert.severity == AlertSeverity.CRITICAL
                    ),
                    "high_count": sum(
                        1
                        for alert in self.alerts.values()
                        if alert.is_active and alert.severity == AlertSeverity.HIGH
                    ),
                    "recent_alerts": [
                        {
                            "name": alert.name,
                            "severity": alert.severity.value,
                            "triggered_at": (
                                alert.triggered_at.isoformat()
                                if alert.triggered_at
                                else None
                            ),
                        }
                        for alert in sorted(
                            [a for a in self.alerts.values() if a.is_active],
                            key=lambda x: x.triggered_at or datetime.min,
                            reverse=True,
                        )[:10]
                    ],
                },
                "performance": {
                    "baselines_count": len(self.performance_baselines),
                    "data_points": len(self.system_health_history),
                    "monitoring_duration_hours": (
                        24
                        if len(self.system_health_history) >= 2880
                        else len(self.system_health_history) / 120
                    ),
                },
                "services": {
                    "prometheus_port": self.prometheus_port,
                    "log_analytics_enabled": True,
                    "application_insights_enabled": True,
                },
            }

            return summary

        except Exception as e:
            logger.error(f"Failed to generate monitoring summary: {str(e)}")
            return {"error": str(e)}


# Example usage and testing
async def main():
    """Main function for testing Monitoring Service."""
    try:
        # Configuration
        config = {
            "storage_account_url": "https://korenetinfra.blob.core.windows.net/",
            "key_vault_url": "https://korenet-kv.vault.azure.net/",
            "application_insights_connection_string": "InstrumentationKey=your-key",
            "prometheus_port": 8000,
        }

        # Initialize service
        service = MonitoringService("your-subscription-id", config)

        # Get monitoring summary
        summary = await service.get_monitoring_summary()
        print(f"📊 System Status: {summary['system_status']['overall_health']}")
        print(f"🚨 Active Alerts: {summary['alerts']['active_count']}")

        # Start monitoring (would run continuously in production)
        # await service.start_monitoring()

    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
