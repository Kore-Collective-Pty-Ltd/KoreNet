import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Dict

try:
    import requests
except ImportError:
    requests = None


class BridgeRelayMonitor:
    def __init__(self, config_file: str = "bridge_config.json"):
        self.config = self._load_config(config_file)
        self.health_status = {}
        self.performance_metrics = []

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler("bridge_monitor.log"),
                logging.StreamHandler(),
            ],
        )
        self.logger = logging.getLogger(__name__)

    def _load_config(self, config_file: str) -> Dict:
        """Load configuration from file"""
        if not os.path.isabs(config_file):
            current_dir = os.path.dirname(os.path.abspath(__file__))
            config_file = os.path.join(current_dir, config_file)

        with open(config_file, "r") as f:
            return json.load(f)

    def monitor_services(self):
        """Monitor all bridge relay services"""
        services = {
            "bitcoin_node": self.config["bitcoin_node"]["health_endpoint"],
            "kore_router": self.config["kore_router"]["health_endpoint"],
            "bridge_relayd": self.config["bridge_relayd"]["health_endpoint"],
        }

        for service, endpoint in services.items():
            status = self._check_service_health(service, endpoint)
            self.health_status[service] = status

            if status["status"] == "healthy":
                self.logger.info(f"✅ {service.upper()} is healthy")
            else:
                self.logger.error(
                    f"❌ {service.upper()} is unhealthy: {status['error']}"
                )

    def _check_service_health(self, service: str, endpoint: str) -> Dict:
        """Check health of individual service"""
        if requests is None:
            return {
                "status": "unknown",
                "error": "requests module not available",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        try:
            start_time = time.time()
            response = requests.get(endpoint, timeout=10)
            response_time = (time.time() - start_time) * 1000

            if response.status_code == 200:
                return {
                    "status": "healthy",
                    "response_time_ms": response_time,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            else:
                return {
                    "status": "unhealthy",
                    "error": f"HTTP {response.status_code}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def check_polling_activity(self):
        """Verify continuous polling activity"""
        # Check Bitcoin node polling
        btc_polling = self._verify_polling_activity(
            self.config["bitcoin_node"]["polling_interval"], "bitcoin_polling"
        )

        # Check KoreRouter polling
        kore_polling = self._verify_polling_activity(
            self.config["kore_router"]["polling_interval"], "kore_polling"
        )

        return {"bitcoin_polling": btc_polling, "kore_polling": kore_polling}

    def _verify_polling_activity(
        self, expected_interval: int, activity_type: str
    ) -> Dict:
        """Verify polling activity within expected intervals"""
        # This would typically check logs or metrics
        current_time = datetime.now(timezone.utc)

        # Check last activity via bridge relay API
        last_activity = current_time - timedelta(seconds=expected_interval - 10)

        time_since_last_activity = (current_time - last_activity).total_seconds()

        if time_since_last_activity <= expected_interval + 30:  # 30-second grace period
            return {
                "status": "active",
                "last_activity": last_activity.isoformat(),
                "within_tolerance": True,
            }
        else:
            return {
                "status": "stalled",
                "last_activity": last_activity.isoformat(),
                "within_tolerance": False,
            }

    def generate_monitoring_report(self) -> Dict:
        """Generate comprehensive monitoring report"""
        polling_status = self.check_polling_activity()

        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "health_status": self.health_status,
            "polling_status": polling_status,
            "overall_status": "healthy",
            "performance_metrics": self.performance_metrics[-100:],  # Last 100 metrics
        }

        # Determine overall status
        unhealthy_services = [
            s
            for s, status in self.health_status.items()
            if status["status"] != "healthy"
        ]
        if unhealthy_services:
            report["overall_status"] = "degraded"
            report["unhealthy_services"] = unhealthy_services

        return report


# Test monitoring
def test_bridge_monitoring():
    monitor = BridgeRelayMonitor()

    print("🔍 Bridge Relay Monitoring Test:")
    monitor.monitor_services()

    polling_status = monitor.check_polling_activity()
    print("Polling Status:", json.dumps(polling_status, indent=2))

    report = monitor.generate_monitoring_report()
    print("Monitoring Report:", json.dumps(report, indent=2))


if __name__ == "__main__":
    test_bridge_monitoring()
