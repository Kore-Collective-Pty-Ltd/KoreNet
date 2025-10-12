#!/usr/bin/env python3
"""
KoreNet AutoHeal Integration Orchestrator
Version: 2.0
Author: KoreOps Security Automation Team

Orchestrates certificate management, API health checks, and service integration
across the KoreNet ecosystem with real-time monitoring and validation.
"""

import os
import sys
import json
import time
import logging
import subprocess
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import socket
import ssl

LOG_DIR = Path("/var/log/korenet")
METRICS_FILE = LOG_DIR / "orchestrator-metrics.json"
STATE_FILE = LOG_DIR / "orchestrator-state.json"
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")

ENDPOINTS = {
    "diag-api": "https://diag-api.korenet.local/health",
    "korenet-api": "https://api.korenet.cloud/health",
    "fabric-data": "http://fabric-data:5001/health",
    "sentinel": "https://sentinel.korenet.cloud/health",
    "vault": "https://vault.korenet.cloud/health",
    "treasury": "https://treasury.korenet.cloud/health",
    "settlement": "https://settlement.korenet.cloud/health",
    "bridge": "https://bridge.korenet.cloud/health",
    "oracle": "https://oracle.korenet.cloud/health",
    "router": "https://router.korenet.cloud/health",
}

CERT_PATHS = [
    "/etc/ssl/certs",
    "/usr/local/share/ca-certificates",
]

AUTOHEAL_SCRIPT = "/home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh"
ROLLBACK_SCRIPT = "/home/ubuntu/repos/KoreNet/ops/scripts/rollback-api.sh"

LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "orchestrator.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collects and stores metrics for monitoring"""
    
    def __init__(self):
        self.metrics = {
            "timestamp": datetime.utcnow().isoformat(),
            "certificate_checks": 0,
            "certificate_failures": 0,
            "api_checks": 0,
            "api_failures": 0,
            "autoheal_triggers": 0,
            "rollback_triggers": 0,
            "last_success": None,
            "last_failure": None,
            "uptime_percentage": 100.0,
            "endpoints": {}
        }
        self._load_metrics()
    
    def _load_metrics(self):
        """Load existing metrics from file"""
        if METRICS_FILE.exists():
            try:
                with open(METRICS_FILE, 'r') as f:
                    stored = json.load(f)
                    self.metrics.update(stored)
            except Exception as e:
                logger.warning(f"Failed to load metrics: {e}")
    
    def save_metrics(self):
        """Save metrics to file"""
        try:
            with open(METRICS_FILE, 'w') as f:
                json.dump(self.metrics, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save metrics: {e}")
    
    def record_certificate_check(self, success: bool):
        """Record certificate check result"""
        self.metrics["certificate_checks"] += 1
        if not success:
            self.metrics["certificate_failures"] += 1
            self.metrics["last_failure"] = datetime.utcnow().isoformat()
        else:
            self.metrics["last_success"] = datetime.utcnow().isoformat()
        self._update_uptime()
    
    def record_api_check(self, endpoint: str, success: bool, response_time: float):
        """Record API health check result"""
        self.metrics["api_checks"] += 1
        if not success:
            self.metrics["api_failures"] += 1
        
        if endpoint not in self.metrics["endpoints"]:
            self.metrics["endpoints"][endpoint] = {
                "total_checks": 0,
                "failures": 0,
                "avg_response_time": 0,
                "last_check": None,
                "last_success": None
            }
        
        ep_metrics = self.metrics["endpoints"][endpoint]
        ep_metrics["total_checks"] += 1
        if not success:
            ep_metrics["failures"] += 1
        else:
            ep_metrics["last_success"] = datetime.utcnow().isoformat()
        
        prev_avg = ep_metrics["avg_response_time"]
        prev_count = ep_metrics["total_checks"] - 1
        ep_metrics["avg_response_time"] = (prev_avg * prev_count + response_time) / ep_metrics["total_checks"]
        ep_metrics["last_check"] = datetime.utcnow().isoformat()
        
        self._update_uptime()
    
    def record_autoheal_trigger(self):
        """Record autoheal script execution"""
        self.metrics["autoheal_triggers"] += 1
    
    def record_rollback_trigger(self):
        """Record rollback script execution"""
        self.metrics["rollback_triggers"] += 1
    
    def _update_uptime(self):
        """Calculate uptime percentage"""
        total_checks = self.metrics["certificate_checks"] + self.metrics["api_checks"]
        total_failures = self.metrics["certificate_failures"] + self.metrics["api_failures"]
        if total_checks > 0:
            self.metrics["uptime_percentage"] = ((total_checks - total_failures) / total_checks) * 100
    
    def get_summary(self) -> Dict:
        """Get metrics summary"""
        return {
            "uptime": f"{self.metrics['uptime_percentage']:.2f}%",
            "total_checks": self.metrics["certificate_checks"] + self.metrics["api_checks"],
            "total_failures": self.metrics["certificate_failures"] + self.metrics["api_failures"],
            "autoheal_triggers": self.metrics["autoheal_triggers"],
            "rollback_triggers": self.metrics["rollback_triggers"],
            "last_success": self.metrics["last_success"],
            "endpoints": len([ep for ep, data in self.metrics["endpoints"].items() 
                            if data["last_success"] is not None])
        }


class CertificateValidator:
    """Validates SSL certificates across the system"""
    
    @staticmethod
    def validate_certificate_file(cert_path: Path) -> Tuple[bool, str]:
        """Validate a certificate file using OpenSSL"""
        try:
            result = subprocess.run(
                ["openssl", "x509", "-in", str(cert_path), "-noout"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                return True, "Valid"
            else:
                return False, f"Invalid: {result.stderr}"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    @staticmethod
    def get_certificate_expiry(cert_path: Path) -> Optional[datetime]:
        """Get certificate expiration date"""
        try:
            result = subprocess.run(
                ["openssl", "x509", "-in", str(cert_path), "-noout", "-enddate"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                date_str = result.stdout.split("=")[1].strip()
                return datetime.strptime(date_str, "%b %d %H:%M:%S %Y %Z")
        except Exception as e:
            logger.error(f"Failed to get expiry for {cert_path}: {e}")
        return None
    
    @staticmethod
    def scan_certificates() -> Dict[str, Dict]:
        """Scan all certificate paths and validate"""
        results = {}
        for cert_dir in CERT_PATHS:
            cert_path = Path(cert_dir)
            if not cert_path.exists():
                continue
            
            for cert_file in cert_path.rglob("*.pem"):
                valid, message = CertificateValidator.validate_certificate_file(cert_file)
                expiry = CertificateValidator.get_certificate_expiry(cert_file) if valid else None
                
                results[str(cert_file)] = {
                    "valid": valid,
                    "message": message,
                    "expiry": expiry.isoformat() if expiry else None,
                    "days_until_expiry": (expiry - datetime.utcnow()).days if expiry else None
                }
        
        return results
    
    @staticmethod
    def check_ssl_endpoint(hostname: str, port: int = 443) -> Tuple[bool, str]:
        """Check SSL certificate for a specific endpoint"""
        try:
            context = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=10) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cert = ssock.getpeercert()
                    return True, "Valid SSL connection"
        except Exception as e:
            return False, f"SSL Error: {str(e)}"


class HealthChecker:
    """Performs health checks on API endpoints"""
    
    @staticmethod
    def check_endpoint(url: str, timeout: int = 10) -> Tuple[bool, float, str]:
        """
        Check endpoint health
        Returns: (success, response_time, message)
        """
        start_time = time.time()
        try:
            response = requests.get(url, timeout=timeout, verify=False)
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                return True, response_time, f"OK ({response.status_code})"
            else:
                return False, response_time, f"HTTP {response.status_code}"
        except requests.exceptions.Timeout:
            return False, timeout, "Timeout"
        except requests.exceptions.ConnectionError:
            return False, time.time() - start_time, "Connection Failed"
        except Exception as e:
            return False, time.time() - start_time, f"Error: {str(e)}"
    
    @staticmethod
    def check_all_endpoints(max_workers: int = 10) -> Dict[str, Dict]:
        """Check all configured endpoints in parallel"""
        results = {}
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_endpoint = {
                executor.submit(HealthChecker.check_endpoint, url): name
                for name, url in ENDPOINTS.items()
            }
            
            for future in as_completed(future_to_endpoint):
                endpoint_name = future_to_endpoint[future]
                try:
                    success, response_time, message = future.result()
                    results[endpoint_name] = {
                        "url": ENDPOINTS[endpoint_name],
                        "success": success,
                        "response_time": response_time,
                        "message": message,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                except Exception as e:
                    results[endpoint_name] = {
                        "url": ENDPOINTS[endpoint_name],
                        "success": False,
                        "response_time": 0,
                        "message": f"Check failed: {str(e)}",
                        "timestamp": datetime.utcnow().isoformat()
                    }
        
        return results


class NotificationService:
    """Handles notifications to Slack/Teams"""
    
    @staticmethod
    def send_slack_notification(message: str, severity: str = "info"):
        """Send notification to Slack webhook"""
        if not SLACK_WEBHOOK_URL:
            logger.warning("Slack webhook URL not configured")
            return False
        
        emoji_map = {
            "success": ":white_check_mark:",
            "warning": ":warning:",
            "error": ":x:",
            "info": ":information_source:"
        }
        
        payload = {
            "text": f"{emoji_map.get(severity, ':bell:')} *KoreNet AutoHeal*\n{message}",
            "username": "KoreNet Orchestrator",
            "icon_emoji": ":robot_face:"
        }
        
        try:
            response = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False
    
    @staticmethod
    def notify_failure(endpoint: str, message: str):
        """Send failure notification"""
        NotificationService.send_slack_notification(
            f"*Failure Detected*\n"
            f"Endpoint: `{endpoint}`\n"
            f"Message: {message}\n"
            f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            severity="error"
        )
    
    @staticmethod
    def notify_recovery(endpoint: str):
        """Send recovery notification"""
        NotificationService.send_slack_notification(
            f"*Service Recovered*\n"
            f"Endpoint: `{endpoint}`\n"
            f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            severity="success"
        )
    
    @staticmethod
    def notify_certificate_expiry(cert_path: str, days_remaining: int):
        """Send certificate expiry warning"""
        NotificationService.send_slack_notification(
            f"*Certificate Expiry Warning*\n"
            f"Certificate: `{cert_path}`\n"
            f"Days Remaining: {days_remaining}\n"
            f"Action Required: Renew certificate",
            severity="warning"
        )


class OrchestrationEngine:
    """Main orchestration engine"""
    
    def __init__(self):
        self.metrics = MetricsCollector()
        self.state = self._load_state()
    
    def _load_state(self) -> Dict:
        """Load orchestrator state"""
        if STATE_FILE.exists():
            try:
                with open(STATE_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load state: {e}")
        return {"failed_endpoints": set(), "last_run": None}
    
    def _save_state(self):
        """Save orchestrator state"""
        try:
            state_to_save = self.state.copy()
            state_to_save["failed_endpoints"] = list(self.state["failed_endpoints"])
            with open(STATE_FILE, 'w') as f:
                json.dump(state_to_save, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    def run_autoheal(self) -> bool:
        """Execute autoheal script"""
        logger.info("🛠 Triggering AutoHeal script...")
        try:
            result = subprocess.run(
                ["bash", AUTOHEAL_SCRIPT],
                capture_output=True,
                text=True,
                timeout=300
            )
            self.metrics.record_autoheal_trigger()
            success = result.returncode == 0
            
            if success:
                logger.info("✅ AutoHeal completed successfully")
            else:
                logger.error(f"❌ AutoHeal failed: {result.stderr}")
            
            return success
        except Exception as e:
            logger.error(f"Failed to run autoheal: {e}")
            return False
    
    def run_rollback(self) -> bool:
        """Execute rollback script"""
        logger.info("🔄 Triggering Rollback script...")
        try:
            result = subprocess.run(
                ["bash", ROLLBACK_SCRIPT],
                capture_output=True,
                text=True,
                timeout=300
            )
            self.metrics.record_rollback_trigger()
            success = result.returncode == 0
            
            if success:
                logger.info("✅ Rollback completed successfully")
            else:
                logger.error(f"❌ Rollback failed: {result.stderr}")
            
            return success
        except Exception as e:
            logger.error(f"Failed to run rollback: {e}")
            return False
    
    def validate_certificates(self) -> bool:
        """Validate all certificates"""
        logger.info("🔐 Validating certificates...")
        cert_results = CertificateValidator.scan_certificates()
        
        failed_certs = [path for path, data in cert_results.items() if not data["valid"]]
        expiring_certs = [
            (path, data["days_until_expiry"]) 
            for path, data in cert_results.items() 
            if data["days_until_expiry"] is not None and data["days_until_expiry"] < 30
        ]
        
        all_valid = len(failed_certs) == 0
        self.metrics.record_certificate_check(all_valid)
        
        if failed_certs:
            logger.warning(f"⚠ Found {len(failed_certs)} invalid certificates")
            for cert in failed_certs:
                logger.warning(f"  - {cert}")
        
        for cert_path, days in expiring_certs:
            logger.warning(f"⏰ Certificate expires in {days} days: {cert_path}")
            NotificationService.notify_certificate_expiry(cert_path, days)
        
        return all_valid
    
    def check_health(self) -> Dict[str, bool]:
        """Check health of all endpoints"""
        logger.info("🏥 Checking endpoint health...")
        results = HealthChecker.check_all_endpoints()
        
        endpoint_status = {}
        for endpoint, data in results.items():
            success = data["success"]
            response_time = data["response_time"]
            
            self.metrics.record_api_check(endpoint, success, response_time)
            endpoint_status[endpoint] = success
            
            if success:
                logger.info(f"  ✅ {endpoint}: OK ({response_time:.2f}s)")
                if endpoint in self.state.get("failed_endpoints", set()):
                    NotificationService.notify_recovery(endpoint)
                    self.state["failed_endpoints"].discard(endpoint)
            else:
                logger.error(f"  ❌ {endpoint}: {data['message']}")
                if endpoint not in self.state.get("failed_endpoints", set()):
                    NotificationService.notify_failure(endpoint, data['message'])
                    if "failed_endpoints" not in self.state:
                        self.state["failed_endpoints"] = set()
                    self.state["failed_endpoints"].add(endpoint)
        
        return endpoint_status
    
    def orchestrate(self):
        """Main orchestration flow"""
        logger.info("=" * 80)
        logger.info("🚀 KoreNet AutoHeal Integration Orchestrator - Starting")
        logger.info("=" * 80)
        
        certs_valid = self.validate_certificates()
        
        endpoint_status = self.check_health()
        
        failed_endpoints = [ep for ep, status in endpoint_status.items() if not status]
        
        if not certs_valid or failed_endpoints:
            logger.warning(f"⚠ Issues detected: {len(failed_endpoints)} endpoints failing")
            
            if self.run_autoheal():
                logger.info("⏳ Waiting 30 seconds for services to stabilize...")
                time.sleep(30)
                
                new_status = self.check_health()
                still_failing = [ep for ep, status in new_status.items() if not status]
                
                if still_failing:
                    logger.error(f"❌ {len(still_failing)} endpoints still failing after autoheal")
                    logger.info("🔄 Attempting rollback...")
                    self.run_rollback()
                else:
                    logger.info("✅ All endpoints recovered after autoheal")
            else:
                logger.error("❌ AutoHeal failed, attempting rollback...")
                self.run_rollback()
        else:
            logger.info("✅ All systems operational")
        
        self.metrics.save_metrics()
        self._save_state()
        
        summary = self.metrics.get_summary()
        logger.info("=" * 80)
        logger.info("📊 Orchestration Summary:")
        logger.info(f"  Uptime: {summary['uptime']}")
        logger.info(f"  Total Checks: {summary['total_checks']}")
        logger.info(f"  Total Failures: {summary['total_failures']}")
        logger.info(f"  AutoHeal Triggers: {summary['autoheal_triggers']}")
        logger.info(f"  Rollback Triggers: {summary['rollback_triggers']}")
        logger.info(f"  Healthy Endpoints: {summary['endpoints']}/{len(ENDPOINTS)}")
        logger.info("=" * 80)


def main():
    """Main entry point"""
    try:
        engine = OrchestrationEngine()
        engine.orchestrate()
        sys.exit(0)
    except KeyboardInterrupt:
        logger.info("\n⏸ Orchestration interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Orchestration failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
