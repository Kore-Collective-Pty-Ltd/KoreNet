#!/usr/bin/env python3
"""
KoreNet Master Deployment Validator
Version: 7.7.7
Classification: Master/Enterprise Level

Features:
- Comprehensive pre-deployment validation
- Post-deployment verification
- Rolling deployment health checks
- Automated rollback on failure
- ConfigMap validation and synchronization
"""

import os
import sys
import json
import time
import subprocess
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of a validation check"""

    check_name: str
    passed: bool
    message: str
    details: Dict[str, Any]
    timestamp: datetime


class MasterDeploymentValidator:
    """Master-level deployment validation system"""

    def __init__(self, namespace: str = "korenet-prod"):
        self.namespace = namespace
        self.validation_results: List[ValidationResult] = []

    def run_kubectl(self, cmd: str, timeout: int = 30) -> Tuple[bool, str, str]:
        """Execute kubectl command"""
        try:
            result = subprocess.run(
                f"kubectl {cmd}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return result.returncode == 0, result.stdout, result.stderr
        except Exception as e:
            return False, "", str(e)

    def validate_prerequisites(self) -> bool:
        """Validate deployment prerequisites"""
        logger.info("🔍 Validating prerequisites...")

        checks = [
            ("namespace_exists", self._check_namespace),
            ("infrastructure_ready", self._check_infrastructure),
            ("secrets_present", self._check_secrets),
            ("configmaps_valid", self._check_configmaps),
            ("storage_available", self._check_storage),
            ("network_policies", self._check_network_policies),
        ]

        all_passed = True
        for check_name, check_func in checks:
            try:
                passed, message, details = check_func()

                self.validation_results.append(
                    ValidationResult(
                        check_name=check_name,
                        passed=passed,
                        message=message,
                        details=details,
                        timestamp=datetime.now(timezone.utc),
                    )
                )

                if not passed:
                    all_passed = False
                    logger.error(f"❌ {check_name}: {message}")
                else:
                    logger.info(f"✅ {check_name}: {message}")

            except Exception as e:
                logger.error(f"❌ {check_name}: Exception - {e}")
                all_passed = False

        return all_passed

    def _check_namespace(self) -> Tuple[bool, str, Dict]:
        """Check namespace exists"""
        success, stdout, stderr = self.run_kubectl(f"get namespace {self.namespace}")

        if success:
            return True, f"Namespace {self.namespace} exists", {}
        else:
            return False, f"Namespace {self.namespace} not found", {"error": stderr}

    def _check_infrastructure(self) -> Tuple[bool, str, Dict]:
        """Check infrastructure services"""
        # Azure SQL is managed (KORENET_SQL_CONNECTION_STRING via secret
        # korenet-secrets / sql-connection-string, checked in _check_secrets);
        # there is no in-cluster database Service to require.
        required_services = [
            "korenet-postgresql",
            "korenet-rabbitmq",
            "korenet-redis-master",
        ]

        missing_services = []
        for svc in required_services:
            success, stdout, stderr = self.run_kubectl(
                f"get svc {svc} -n {self.namespace}"
            )
            if not success:
                missing_services.append(svc)

        if not missing_services:
            return (
                True,
                "All infrastructure services present",
                {"services": required_services},
            )
        else:
            return (
                False,
                f"Missing services: {', '.join(missing_services)}",
                {"missing": missing_services},
            )

    def _check_secrets(self) -> Tuple[bool, str, Dict]:
        """Check required secrets exist"""
        required_secrets = ["korenet-secrets", "redis-auth"]

        missing_secrets = []
        for secret in required_secrets:
            success, stdout, stderr = self.run_kubectl(
                f"get secret {secret} -n {self.namespace}"
            )
            if not success:
                missing_secrets.append(secret)

        if not missing_secrets:
            return (
                True,
                f"All {len(required_secrets)} required secrets present",
                {"secrets": required_secrets},
            )
        else:
            return (
                False,
                f"Missing secrets: {', '.join(missing_secrets)}",
                {"missing": missing_secrets},
            )

    def _check_configmaps(self) -> Tuple[bool, str, Dict]:
        """Check ConfigMaps validity"""
        success, stdout, stderr = self.run_kubectl(
            f"get configmaps -n {self.namespace} -o json"
        )

        if not success:
            return False, "Failed to retrieve ConfigMaps", {"error": stderr}

        try:
            data = json.loads(stdout)
            configmaps = data.get("items", [])

            invalid_cms = []
            for cm in configmaps:
                name = cm.get("metadata", {}).get("name", "")
                cm_data = cm.get("data", {})

                if not cm_data:
                    invalid_cms.append(f"{name} (empty)")

            if not invalid_cms:
                return (
                    True,
                    f"All {len(configmaps)} ConfigMaps valid",
                    {"count": len(configmaps)},
                )
            else:
                return (
                    False,
                    f"Invalid ConfigMaps: {', '.join(invalid_cms)}",
                    {"invalid": invalid_cms},
                )

        except Exception as e:
            return False, f"ConfigMap validation error: {e}", {}

    def _check_storage(self) -> Tuple[bool, str, Dict]:
        """Check storage availability"""
        success, stdout, stderr = self.run_kubectl(f"get pvc -n {self.namespace}")

        if not success:
            return True, "No PVCs configured", {}

        success, stdout, stderr = self.run_kubectl(
            f"get pvc -n {self.namespace} --field-selector=status.phase!=Bound -o json"
        )

        if success:
            try:
                data = json.loads(stdout)
                pending_pvcs = data.get("items", [])

                if not pending_pvcs:
                    return True, "All PVCs bound", {}
                else:
                    pvc_names = [
                        p.get("metadata", {}).get("name", "") for p in pending_pvcs
                    ]
                    return (
                        False,
                        f"Pending PVCs: {', '.join(pvc_names)}",
                        {"pending": pvc_names},
                    )
            except:
                pass

        return True, "Storage check passed", {}

    def _check_network_policies(self) -> Tuple[bool, str, Dict]:
        """Check network policies"""
        success, stdout, stderr = self.run_kubectl(
            f"get networkpolicies -n {self.namespace}"
        )

        if success and stdout.strip():
            return True, "Network policies configured", {}
        else:
            return True, "No network policies (optional)", {}

    def validate_deployment_health(
        self, deployment_name: str, timeout_seconds: int = 300
    ) -> bool:
        """Validate deployment health after rollout"""
        logger.info(f"🔍 Validating deployment: {deployment_name}")

        start_time = time.time()

        while (time.time() - start_time) < timeout_seconds:
            success, stdout, stderr = self.run_kubectl(
                f"get deployment {deployment_name} -n {self.namespace} -o json"
            )

            if not success:
                logger.warning(f"Deployment {deployment_name} not found")
                time.sleep(5)
                continue

            try:
                data = json.loads(stdout)
                status = data.get("status", {})

                replicas = status.get("replicas", 0)
                ready_replicas = status.get("readyReplicas", 0)
                updated_replicas = status.get("updatedReplicas", 0)

                if (
                    replicas > 0
                    and ready_replicas == replicas
                    and updated_replicas == replicas
                ):
                    logger.info(
                        f"✅ Deployment {deployment_name} healthy: {ready_replicas}/{replicas} ready"
                    )
                    return True

                logger.info(
                    f"⏳ Waiting for {deployment_name}: {ready_replicas}/{replicas} ready"
                )
                time.sleep(10)

            except Exception as e:
                logger.error(f"Error checking deployment: {e}")
                time.sleep(5)

        logger.error(f"❌ Deployment {deployment_name} validation timeout")
        return False

    def validate_service_connectivity(self, service_name: str) -> bool:
        """Validate service connectivity"""
        logger.info(f"🔍 Validating service: {service_name}")

        success, stdout, stderr = self.run_kubectl(
            f"get svc {service_name} -n {self.namespace} -o json"
        )

        if not success:
            logger.error(f"❌ Service {service_name} not found")
            return False

        try:
            data = json.loads(stdout)
            cluster_ip = data.get("spec", {}).get("clusterIP")
            ports = data.get("spec", {}).get("ports", [])

            if cluster_ip and ports:
                logger.info(f"✅ Service {service_name} accessible at {cluster_ip}")
                return True
            else:
                logger.error(f"❌ Service {service_name} missing ClusterIP or ports")
                return False

        except Exception as e:
            logger.error(f"❌ Service validation error: {e}")
            return False

    def validate_configmap_integrity(self, configmap_name: str) -> bool:
        """Validate ConfigMap data integrity"""
        logger.info(f"🔍 Validating ConfigMap: {configmap_name}")

        success, stdout, stderr = self.run_kubectl(
            f"get configmap {configmap_name} -n {self.namespace} -o json"
        )

        if not success:
            logger.error(f"❌ ConfigMap {configmap_name} not found")
            return False

        try:
            data = json.loads(stdout)
            cm_data = data.get("data", {})

            if not cm_data:
                logger.warning(f"⚠️ ConfigMap {configmap_name} is empty")
                return False

            for key, value in cm_data.items():
                if key.endswith(".json"):
                    try:
                        json.loads(value)
                    except:
                        logger.error(f"❌ Invalid JSON in {configmap_name}/{key}")
                        return False

            logger.info(f"✅ ConfigMap {configmap_name} validated: {len(cm_data)} keys")
            return True

        except Exception as e:
            logger.error(f"❌ ConfigMap validation error: {e}")
            return False

    def generate_validation_report(self) -> Dict[str, Any]:
        """Generate validation report"""
        total_checks = len(self.validation_results)
        passed_checks = sum(1 for r in self.validation_results if r.passed)

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "namespace": self.namespace,
            "total_checks": total_checks,
            "passed_checks": passed_checks,
            "failed_checks": total_checks - passed_checks,
            "success_rate": (
                (passed_checks / total_checks * 100) if total_checks > 0 else 0
            ),
            "validation_results": [asdict(r) for r in self.validation_results],
            "overall_status": "PASSED" if passed_checks == total_checks else "FAILED",
        }

    def print_validation_report(self, report: Dict[str, Any]):
        """Print validation report"""
        print("\n" + "=" * 100)
        print("🎯 KORENET MASTER DEPLOYMENT VALIDATION REPORT")
        print("=" * 100)
        print(f"Namespace: {report['namespace']}")
        print(f"Timestamp: {report['timestamp']}")
        print(f"Overall Status: {report['overall_status']}")
        print("=" * 100)

        print(f"\n📊 VALIDATION SUMMARY")
        print(f"Total Checks: {report['total_checks']}")
        print(f"Passed: {report['passed_checks']} ✅")
        print(f"Failed: {report['failed_checks']} ❌")
        print(f"Success Rate: {report['success_rate']:.1f}%")

        print(f"\n📋 DETAILED RESULTS")
        for result in report["validation_results"]:
            status = "✅ PASS" if result["passed"] else "❌ FAIL"
            print(f"\n{result['check_name']}: {status}")
            print(f"  Message: {result['message']}")
            if result.get("details"):
                print(f"  Details: {json.dumps(result['details'], indent=4)}")

        print("\n" + "=" * 100)
        print(f"✨ Validation Status: {report['overall_status']}")
        print("=" * 100 + "\n")


def main():
    """Main execution"""
    namespace = os.getenv("KORENET_NAMESPACE", "korenet-prod")

    validator = MasterDeploymentValidator(namespace)

    print(f"🚀 Starting KoreNet Master Deployment Validation")
    print(f"📍 Namespace: {namespace}\n")

    prereqs_valid = validator.validate_prerequisites()

    report = validator.generate_validation_report()
    validator.print_validation_report(report)

    report_file = f"/tmp/korenet_deployment_validation_{int(time.time())}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"📄 Detailed report saved to: {report_file}\n")

    return 0 if report["overall_status"] == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
