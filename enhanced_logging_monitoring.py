#!/usr/bin/env python3
"""
🚀 KoreNet Enhanced Logging & Monitoring System
======================================================================
ENH-003 Quick Win: Enhanced Logging & Monitoring (2-3 days)
- Implement comprehensive logging across all systems
- Improve debugging and troubleshooting capabilities  
- Add system visibility and monitoring
======================================================================
"""

import logging
import json
import time
import os
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
import threading
import queue
import requests
from typing import Dict, Any, Optional


class KoreNetMonitoringSystem:
    def __init__(self):
        self.setup_enhanced_logging()
        self.metrics_queue = queue.Queue()
        self.alert_thresholds = {
            "transaction_failure_rate": 0.05,  # 5%
            "api_response_time": 5.0,  # 5 seconds
            "memory_usage": 0.85,  # 85%
            "error_rate": 0.03,  # 3%
        }
        self.monitoring_thread = None
        self.start_monitoring()

        self.logger.info("🌟 KoreNet Enhanced Monitoring System Initialized")

    def setup_enhanced_logging(self):
        """Setup comprehensive logging system"""

        # Create logs directory
        logs_dir = "logs"
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir)

        # Main logger
        self.logger = logging.getLogger("KoreNet")
        self.logger.setLevel(logging.DEBUG)

        # Clear existing handlers
        self.logger.handlers.clear()

        # Console handler with colors
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_format = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        console_handler.setFormatter(console_format)

        # File handler with rotation
        file_handler = RotatingFileHandler(
            f"{logs_dir}/korenet.log", maxBytes=10 * 1024 * 1024, backupCount=5  # 10MB
        )
        file_handler.setLevel(logging.DEBUG)
        file_format = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
        )
        file_handler.setFormatter(file_format)

        # Error handler (separate file for errors)
        error_handler = RotatingFileHandler(
            f"{logs_dir}/korenet_errors.log",
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3,
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(file_format)

        # Transaction handler (separate file for transactions)
        transaction_handler = RotatingFileHandler(
            f"{logs_dir}/korenet_transactions.log",
            maxBytes=20 * 1024 * 1024,  # 20MB
            backupCount=10,
        )
        transaction_handler.setLevel(logging.INFO)
        transaction_handler.setFormatter(file_format)

        # Add all handlers
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(error_handler)
        self.logger.addHandler(transaction_handler)

        # Performance logger
        self.perf_logger = logging.getLogger("KoreNet.Performance")
        perf_handler = RotatingFileHandler(
            f"{logs_dir}/korenet_performance.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
        )
        perf_handler.setFormatter(file_format)
        self.perf_logger.addHandler(perf_handler)
        self.perf_logger.setLevel(logging.INFO)

        # Security logger
        self.security_logger = logging.getLogger("KoreNet.Security")
        security_handler = RotatingFileHandler(
            f"{logs_dir}/korenet_security.log", maxBytes=5 * 1024 * 1024, backupCount=5
        )
        security_handler.setFormatter(file_format)
        self.security_logger.addHandler(security_handler)
        self.security_logger.setLevel(logging.WARNING)

    def log_transaction(
        self,
        transaction_type: str,
        transaction_data: Dict[str, Any],
        status: str = "STARTED",
    ):
        """Enhanced transaction logging"""

        transaction_log = {
            "timestamp": datetime.now().isoformat(),
            "transaction_type": transaction_type,
            "transaction_id": transaction_data.get("transaction_id", "UNKNOWN"),
            "amount": transaction_data.get("amount"),
            "currency": transaction_data.get("currency"),
            "source": transaction_data.get("source"),
            "destination": transaction_data.get("destination"),
            "status": status,
            "metadata": transaction_data,
        }

        self.logger.info(f"TRANSACTION: {json.dumps(transaction_log)}")

        # Add to metrics
        self.add_metric(
            "transaction",
            {"type": transaction_type, "status": status, "timestamp": time.time()},
        )

    def log_api_call(
        self,
        endpoint: str,
        method: str,
        response_time: float,
        status_code: int,
        error: Optional[str] = None,
    ):
        """Enhanced API call logging"""

        api_log = {
            "timestamp": datetime.now().isoformat(),
            "endpoint": endpoint,
            "method": method,
            "response_time": response_time,
            "status_code": status_code,
            "error": error,
        }

        if status_code >= 400:
            self.logger.error(f"API_ERROR: {json.dumps(api_log)}")
        else:
            self.logger.info(f"API_CALL: {json.dumps(api_log)}")

        # Performance monitoring
        self.perf_logger.info(
            f"API_PERFORMANCE: {endpoint} - {response_time:.3f}s - {status_code}"
        )

        # Add to metrics
        self.add_metric(
            "api_call",
            {
                "endpoint": endpoint,
                "response_time": response_time,
                "status_code": status_code,
                "timestamp": time.time(),
            },
        )

    def log_security_event(
        self, event_type: str, details: Dict[str, Any], severity: str = "WARNING"
    ):
        """Enhanced security event logging"""

        security_log = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "severity": severity,
            "details": details,
            "source_ip": details.get("ip_address", "UNKNOWN"),
            "user_agent": details.get("user_agent", "UNKNOWN"),
        }

        if severity == "CRITICAL":
            self.security_logger.critical(
                f"SECURITY_CRITICAL: {json.dumps(security_log)}"
            )
        elif severity == "ERROR":
            self.security_logger.error(f"SECURITY_ERROR: {json.dumps(security_log)}")
        else:
            self.security_logger.warning(
                f"SECURITY_WARNING: {json.dumps(security_log)}"
            )

    def add_metric(self, metric_type: str, data: Dict[str, Any]):
        """Add metric to monitoring queue"""

        metric = {"type": metric_type, "timestamp": time.time(), "data": data}

        try:
            self.metrics_queue.put_nowait(metric)
        except queue.Full:
            self.logger.warning("Metrics queue full, dropping metric")

    def start_monitoring(self):
        """Start background monitoring thread"""

        def monitor_loop():
            while True:
                try:
                    self.process_metrics()
                    self.check_system_health()
                    time.sleep(30)  # Check every 30 seconds
                except Exception as e:
                    self.logger.error(f"Monitoring error: {str(e)}")
                    time.sleep(60)  # Wait longer on error

        self.monitoring_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitoring_thread.start()
        self.logger.info("🔄 Background monitoring started")

    def process_metrics(self):
        """Process queued metrics"""

        metrics_processed = 0
        while not self.metrics_queue.empty() and metrics_processed < 100:
            try:
                metric = self.metrics_queue.get_nowait()
                self.analyze_metric(metric)
                metrics_processed += 1
            except queue.Empty:
                break

        if metrics_processed > 0:
            self.perf_logger.info(f"Processed {metrics_processed} metrics")

    def analyze_metric(self, metric: Dict[str, Any]):
        """Analyze individual metric for alerts"""

        metric_type = metric["type"]
        data = metric["data"]

        # API response time alerts
        if metric_type == "api_call":
            response_time = data.get("response_time", 0)
            if response_time > self.alert_thresholds["api_response_time"]:
                self.trigger_alert(
                    "HIGH_API_RESPONSE_TIME",
                    {
                        "endpoint": data.get("endpoint"),
                        "response_time": response_time,
                        "threshold": self.alert_thresholds["api_response_time"],
                    },
                )

        # Transaction failure alerts
        elif metric_type == "transaction":
            status = data.get("status")
            if status in ["FAILED", "ERROR", "REJECTED"]:
                self.trigger_alert(
                    "TRANSACTION_FAILURE",
                    {
                        "transaction_type": data.get("type"),
                        "status": status,
                        "timestamp": data.get("timestamp"),
                    },
                )

    def check_system_health(self):
        """Check overall system health"""

        try:
            # Memory usage check
            import psutil

            memory_percent = psutil.virtual_memory().percent / 100

            if memory_percent > self.alert_thresholds["memory_usage"]:
                self.trigger_alert(
                    "HIGH_MEMORY_USAGE",
                    {
                        "memory_percent": memory_percent,
                        "threshold": self.alert_thresholds["memory_usage"],
                    },
                )

            # Disk space check
            disk_percent = psutil.disk_usage("/").percent / 100
            if disk_percent > 0.9:  # 90%
                self.trigger_alert(
                    "HIGH_DISK_USAGE", {"disk_percent": disk_percent, "threshold": 0.9}
                )

            # Log system health
            self.perf_logger.info(
                f"SYSTEM_HEALTH: Memory={memory_percent:.1%}, Disk={disk_percent:.1%}"
            )

        except ImportError:
            self.logger.warning("psutil not available, skipping system health checks")
        except Exception as e:
            self.logger.error(f"System health check error: {str(e)}")

    def trigger_alert(self, alert_type: str, details: Dict[str, Any]):
        """Trigger system alert"""

        alert = {
            "timestamp": datetime.now().isoformat(),
            "alert_type": alert_type,
            "severity": self.get_alert_severity(alert_type),
            "details": details,
        }

        # Log alert
        if alert["severity"] == "CRITICAL":
            self.logger.critical(f"ALERT_CRITICAL: {json.dumps(alert)}")
        elif alert["severity"] == "HIGH":
            self.logger.error(f"ALERT_HIGH: {json.dumps(alert)}")
        else:
            self.logger.warning(f"ALERT_MEDIUM: {json.dumps(alert)}")

        # Save alert to file
        self.save_alert(alert)

        # Send notification (if configured)
        self.send_alert_notification(alert)

    def get_alert_severity(self, alert_type: str) -> str:
        """Get alert severity level"""

        critical_alerts = ["TRANSACTION_FAILURE", "SECURITY_BREACH", "SYSTEM_DOWN"]
        high_alerts = ["HIGH_MEMORY_USAGE", "HIGH_DISK_USAGE", "API_ERROR_RATE"]

        if alert_type in critical_alerts:
            return "CRITICAL"
        elif alert_type in high_alerts:
            return "HIGH"
        else:
            return "MEDIUM"

    def save_alert(self, alert: Dict[str, Any]):
        """Save alert to alerts file"""

        alerts_file = "logs/korenet_alerts.jsonl"
        try:
            with open(alerts_file, "a") as f:
                f.write(json.dumps(alert) + "\n")
        except Exception as e:
            self.logger.error(f"Failed to save alert: {str(e)}")

    def send_alert_notification(self, alert: Dict[str, Any]):
        """Send alert notification (webhook, email, etc.)"""

        # Example webhook notification
        webhook_url = os.getenv("KORENET_ALERT_WEBHOOK")
        if webhook_url:
            try:
                requests.post(webhook_url, json=alert, timeout=5)
            except Exception as e:
                self.logger.error(f"Failed to send alert notification: {str(e)}")

    def generate_monitoring_report(self) -> Dict[str, Any]:
        """Generate comprehensive monitoring report"""

        report = {
            "timestamp": datetime.now().isoformat(),
            "system_status": "HEALTHY",
            "metrics_processed": 0,
            "alerts_triggered": 0,
            "performance_summary": {},
            "error_summary": {},
        }

        # Read recent logs for analysis
        try:
            # Performance metrics
            with open("logs/korenet_performance.log", "r") as f:
                performance_lines = f.readlines()[-100:]  # Last 100 lines
                report["performance_summary"] = self.analyze_performance_logs(
                    performance_lines
                )

            # Error analysis
            with open("logs/korenet_errors.log", "r") as f:
                error_lines = f.readlines()[-50:]  # Last 50 errors
                report["error_summary"] = self.analyze_error_logs(error_lines)

        except FileNotFoundError:
            self.logger.warning("Log files not found for report generation")

        return report

    def analyze_performance_logs(self, log_lines) -> Dict[str, Any]:
        """Analyze performance log entries"""

        api_times = []
        for line in log_lines:
            if "API_PERFORMANCE" in line:
                try:
                    parts = line.split(" - ")
                    response_time = float(parts[-2].replace("s", ""))
                    api_times.append(response_time)
                except:
                    continue

        if api_times:
            return {
                "avg_response_time": sum(api_times) / len(api_times),
                "max_response_time": max(api_times),
                "min_response_time": min(api_times),
                "total_api_calls": len(api_times),
            }

        return {"status": "No performance data available"}

    def analyze_error_logs(self, log_lines) -> Dict[str, Any]:
        """Analyze error log entries"""

        error_types = {}
        for line in log_lines:
            if " - ERROR - " in line:
                try:
                    error_msg = line.split(" - ERROR - ")[-1]
                    error_type = error_msg.split(":")[0]
                    error_types[error_type] = error_types.get(error_type, 0) + 1
                except:
                    continue

        return {
            "total_errors": sum(error_types.values()),
            "error_types": error_types,
            "error_rate": len(error_types),
        }


# Global monitoring instance
monitoring_system = None


def get_monitoring_system() -> KoreNetMonitoringSystem:
    """Get global monitoring system instance"""
    global monitoring_system
    if monitoring_system is None:
        monitoring_system = KoreNetMonitoringSystem()
    return monitoring_system


def log_transaction(
    transaction_type: str, transaction_data: Dict[str, Any], status: str = "STARTED"
):
    """Convenience function for transaction logging"""
    get_monitoring_system().log_transaction(transaction_type, transaction_data, status)


def log_api_call(
    endpoint: str,
    method: str,
    response_time: float,
    status_code: int,
    error: Optional[str] = None,
):
    """Convenience function for API call logging"""
    get_monitoring_system().log_api_call(
        endpoint, method, response_time, status_code, error
    )


def log_security_event(
    event_type: str, details: Dict[str, Any], severity: str = "WARNING"
):
    """Convenience function for security event logging"""
    get_monitoring_system().log_security_event(event_type, details, severity)


def main():
    """Demo the enhanced monitoring system"""

    print("🌟 KoreNet Enhanced Logging & Monitoring System")
    print("======================================================================")

    # Initialize monitoring
    monitor = get_monitoring_system()

    # Demo transaction logging
    print("🔄 Testing transaction logging...")
    log_transaction(
        "USDT_TRANSFER",
        {
            "transaction_id": "TEST_001",
            "amount": 1000,
            "currency": "USDT",
            "source": "Vale",
            "destination": "OKX",
        },
        "COMPLETED",
    )

    # Demo API call logging
    print("🔄 Testing API call logging...")
    log_api_call("/api/transfer", "POST", 1.5, 200)
    log_api_call("/api/balance", "GET", 0.3, 200)
    log_api_call("/api/invalid", "POST", 5.2, 404, "Endpoint not found")

    # Demo security logging
    print("🔄 Testing security logging...")
    log_security_event(
        "FAILED_LOGIN",
        {
            "ip_address": "192.168.1.100",
            "user_agent": "Test Browser",
            "attempted_user": "admin",
        },
        "WARNING",
    )

    # Generate report
    print("📊 Generating monitoring report...")
    report = monitor.generate_monitoring_report()

    print("\n✅ MONITORING SYSTEM DEMONSTRATION COMPLETE")
    print("======================================================================")
    print("📋 Features implemented:")
    print("   ✅ Comprehensive logging system")
    print("   ✅ Real-time monitoring and alerting")
    print("   ✅ Performance tracking")
    print("   ✅ Security event logging")
    print("   ✅ Automated report generation")
    print("   ✅ Background health monitoring")
    print("======================================================================")

    return True


if __name__ == "__main__":
    main()
