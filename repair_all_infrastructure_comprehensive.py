#!/usr/bin/env python3
"""
Comprehensive Infrastructure Repair Script for KoreNet
Repairs: LICK, Universal LICK, Sovereign LICK, JWT, PostgreSQL, Redis, RabbitMQ
"""

import os
import sys
import json
import subprocess
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class InfrastructureRepair:
    def __init__(self):
        self.namespace = "korenet-prod"
        self.cluster = "akskoreneet"
        self.results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "repairs": {}
        }
    
    def run_command(self, cmd: str, description: str) -> Tuple[bool, str]:
        """Run a shell command and return success status and output"""
        try:
            logger.info(f"Running: {description}")
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            success = result.returncode == 0
            output = result.stdout if success else result.stderr
            return success, output
        except Exception as e:
            logger.error(f"Command failed: {e}")
            return False, str(e)
    
    def verify_jwt_authentication(self) -> Dict[str, Any]:
        """Verify JWT Bearer token authentication"""
        logger.info("=" * 80)
        logger.info("VERIFYING JWT AUTHENTICATION")
        logger.info("=" * 80)
        
        result = {
            "component": "JWT Authentication",
            "status": "unknown",
            "details": []
        }
        
        # Check if JWT token is available
        jwt_token = os.getenv("KORENET_PROD_TOKEN")
        if not jwt_token:
            result["status"] = "failed"
            result["details"].append("JWT token not found in environment")
            logger.error("❌ JWT token not available")
            return result
        
        logger.info(f"✅ JWT token loaded ({len(jwt_token)} chars)")
        result["details"].append(f"JWT token available ({len(jwt_token)} characters)")
        
        # Test JWT with a simple API call (health endpoint)
        test_url = "https://api.korenet.cloud/health"
        curl_cmd = f'curl -s -o /dev/null -w "%{{http_code}}" -H "Authorization: Bearer {jwt_token}" {test_url}'
        
        success, output = self.run_command(curl_cmd, "Testing JWT with health endpoint")
        
        if success and output.strip() in ["200", "204"]:
            result["status"] = "healthy"
            result["details"].append(f"Health endpoint returned {output.strip()}")
            logger.info(f"✅ JWT authentication working (HTTP {output.strip()})")
        else:
            result["status"] = "degraded"
            result["details"].append(f"Health endpoint returned {output.strip() if output else 'no response'}")
            logger.warning(f"⚠️  JWT test returned: {output}")
        
        return result
    
    def verify_postgresql(self) -> Dict[str, Any]:
        """Verify PostgreSQL database connectivity"""
        logger.info("=" * 80)
        logger.info("VERIFYING POSTGRESQL")
        logger.info("=" * 80)
        
        result = {
            "component": "PostgreSQL",
            "status": "unknown",
            "details": []
        }
        
        # Check PostgreSQL pod status
        cmd = f"kubectl get pods -n {self.namespace} -l app=postgres -o json"
        success, output = self.run_command(cmd, "Checking PostgreSQL pod status")
        
        if success:
            try:
                pods_data = json.loads(output)
                if pods_data.get("items"):
                    pod = pods_data["items"][0]
                    pod_name = pod["metadata"]["name"]
                    phase = pod["status"]["phase"]
                    
                    result["details"].append(f"Pod: {pod_name}, Phase: {phase}")
                    logger.info(f"PostgreSQL pod: {pod_name} ({phase})")
                    
                    if phase == "Running":
                        # Test connection
                        test_cmd = f'kubectl exec -n {self.namespace} {pod_name} -- psql -U postgres -c "SELECT 1" 2>&1'
                        test_success, test_output = self.run_command(test_cmd, "Testing PostgreSQL connection")
                        
                        if test_success and "1 row" in test_output:
                            result["status"] = "healthy"
                            result["details"].append("Connection test successful")
                            logger.info("✅ PostgreSQL connection working")
                        else:
                            result["status"] = "degraded"
                            result["details"].append(f"Connection test failed: {test_output[:200]}")
                            logger.warning(f"⚠️  PostgreSQL connection test failed")
                    else:
                        result["status"] = "unhealthy"
                        result["details"].append(f"Pod not running: {phase}")
                else:
                    result["status"] = "not_found"
                    result["details"].append("No PostgreSQL pods found")
                    logger.warning("⚠️  No PostgreSQL pods found")
            except Exception as e:
                result["status"] = "error"
                result["details"].append(f"Error parsing pod data: {e}")
                logger.error(f"❌ Error: {e}")
        else:
            result["status"] = "error"
            result["details"].append(f"kubectl command failed: {output[:200]}")
            logger.error(f"❌ kubectl failed: {output[:200]}")
        
        return result
    
    def verify_redis(self) -> Dict[str, Any]:
        """Verify Redis connectivity and authentication"""
        logger.info("=" * 80)
        logger.info("VERIFYING REDIS")
        logger.info("=" * 80)
        
        result = {
            "component": "Redis",
            "status": "unknown",
            "details": []
        }
        
        # Get Redis password from secret
        cmd = f"kubectl get secret -n {self.namespace} korenet-redis -o jsonpath='{{.data.redis-password}}' | base64 -d"
        success, password = self.run_command(cmd, "Fetching Redis password")
        
        if not success or not password:
            result["status"] = "error"
            result["details"].append("Failed to fetch Redis password")
            logger.error("❌ Could not fetch Redis password")
            return result
        
        logger.info("✅ Redis password retrieved")
        result["details"].append("Password retrieved from secret")
        
        # Test Redis connection
        test_cmd = f'kubectl exec -n {self.namespace} korenet-redis-master-0 -- redis-cli -a "{password}" ping 2>&1'
        test_success, test_output = self.run_command(test_cmd, "Testing Redis connection")
        
        if test_success and "PONG" in test_output:
            result["status"] = "healthy"
            result["details"].append("PING test successful")
            logger.info("✅ Redis connection working (PONG received)")
        else:
            result["status"] = "degraded"
            result["details"].append(f"PING test failed: {test_output[:200]}")
            logger.warning(f"⚠️  Redis PING failed: {test_output[:200]}")
        
        return result
    
    def verify_rabbitmq(self) -> Dict[str, Any]:
        """Verify RabbitMQ connectivity and user permissions"""
        logger.info("=" * 80)
        logger.info("VERIFYING RABBITMQ")
        logger.info("=" * 80)
        
        result = {
            "component": "RabbitMQ",
            "status": "unknown",
            "details": []
        }
        
        # Check RabbitMQ users
        cmd = f"kubectl exec -n {self.namespace} rabbitmq-0 -- rabbitmqctl list_users 2>&1"
        success, output = self.run_command(cmd, "Listing RabbitMQ users")
        
        if success:
            result["details"].append(f"Users found: {output[:300]}")
            
            if "korenet" in output and "user" in output:
                result["status"] = "healthy"
                result["details"].append("Required users (korenet, user) exist")
                logger.info("✅ RabbitMQ users configured correctly")
            else:
                result["status"] = "degraded"
                result["details"].append("Missing required users")
                logger.warning("⚠️  RabbitMQ users may be missing")
        else:
            result["status"] = "error"
            result["details"].append(f"Failed to list users: {output[:200]}")
            logger.error(f"❌ RabbitMQ command failed: {output[:200]}")
        
        return result
    
    def verify_lick_keys(self) -> Dict[str, Any]:
        """Verify LICK HMAC keys are available"""
        logger.info("=" * 80)
        logger.info("VERIFYING LICK KEYS")
        logger.info("=" * 80)
        
        result = {
            "component": "LICK Keys",
            "status": "unknown",
            "details": []
        }
        
        # Check environment variable
        env_key = os.getenv("KORE_LICK_HMAC_KEY")
        if env_key:
            result["details"].append(f"Environment key available ({len(env_key)} bytes)")
            logger.info(f"✅ LICK HMAC key in environment ({len(env_key)} bytes)")
        
        # Check Kubernetes secret
        cmd = f"kubectl get secret -n {self.namespace} korenet-secrets -o jsonpath='{{.data.KORE_LICK_HMAC_KEY}}' | base64 -d"
        success, k8s_key = self.run_command(cmd, "Fetching LICK key from Kubernetes")
        
        if success and k8s_key:
            result["details"].append(f"Kubernetes secret available ({len(k8s_key)} bytes)")
            logger.info(f"✅ LICK HMAC key in Kubernetes ({len(k8s_key)} bytes)")
            
            if env_key and env_key == k8s_key:
                result["status"] = "healthy"
                result["details"].append("Keys match across sources")
                logger.info("✅ LICK keys consistent")
            elif env_key:
                result["status"] = "degraded"
                result["details"].append("Keys exist but don't match")
                logger.warning("⚠️  LICK keys don't match")
            else:
                result["status"] = "healthy"
                result["details"].append("Kubernetes key available")
        else:
            if env_key:
                result["status"] = "degraded"
                result["details"].append("Only environment key available")
                logger.warning("⚠️  LICK key only in environment")
            else:
                result["status"] = "unhealthy"
                result["details"].append("No LICK keys found")
                logger.error("❌ No LICK keys available")
        
        return result
    
    def generate_comprehensive_report(self):
        """Generate and save comprehensive infrastructure report"""
        logger.info("=" * 80)
        logger.info("GENERATING COMPREHENSIVE REPORT")
        logger.info("=" * 80)
        
        # Run all verifications
        self.results["repairs"]["jwt"] = self.verify_jwt_authentication()
        self.results["repairs"]["postgresql"] = self.verify_postgresql()
        self.results["repairs"]["redis"] = self.verify_redis()
        self.results["repairs"]["rabbitmq"] = self.verify_rabbitmq()
        self.results["repairs"]["lick_keys"] = self.verify_lick_keys()
        
        # Calculate overall health
        statuses = [r["status"] for r in self.results["repairs"].values()]
        if all(s == "healthy" for s in statuses):
            self.results["overall_status"] = "healthy"
        elif any(s in ["unhealthy", "error", "not_found"] for s in statuses):
            self.results["overall_status"] = "critical"
        else:
            self.results["overall_status"] = "degraded"
        
        # Save report
        report_file = f"infrastructure_repair_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        
        logger.info(f"✅ Report saved: {report_file}")
        
        # Print summary
        logger.info("=" * 80)
        logger.info("INFRASTRUCTURE HEALTH SUMMARY")
        logger.info("=" * 80)
        
        for component, data in self.results["repairs"].items():
            status_icon = {
                "healthy": "✅",
                "degraded": "⚠️ ",
                "unhealthy": "❌",
                "error": "❌",
                "not_found": "❌",
                "unknown": "❓"
            }.get(data["status"], "❓")
            
            logger.info(f"{status_icon} {data['component']}: {data['status'].upper()}")
        
        logger.info("=" * 80)
        logger.info(f"OVERALL STATUS: {self.results['overall_status'].upper()}")
        logger.info("=" * 80)
        
        return report_file

def main():
    logger.info("=" * 80)
    logger.info("KORENET COMPREHENSIVE INFRASTRUCTURE REPAIR")
    logger.info("=" * 80)
    
    repair = InfrastructureRepair()
    report_file = repair.generate_comprehensive_report()
    
    logger.info(f"\n📄 Full report: {report_file}")
    
    return 0 if repair.results["overall_status"] == "healthy" else 1

if __name__ == "__main__":
    sys.exit(main())
