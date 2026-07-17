#!/usr/bin/env python3
"""
KoreOps Validation & Monitoring System
Version: 2.4.0
Purpose: Real-time health checks, validation, and monitoring
"""

import asyncio
import json
import hashlib
import requests
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
from enum import Enum


class HealthStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ValidationMonitor:
    def __init__(self):
        self.version = "2.4.0"
        self.metrics_dir = Path("/home/ubuntu/repos/KoreOps/metrics")
        self.metrics_dir.mkdir(parents=True, exist_ok=True)

        self.endpoints = {
            "controlcenter_api": {
                "url": "https://controlcenter-backend.azurewebsites.net",
                "health_path": "/",
                "timeout": 10,
                "critical": True,
            },
            "sentinel_api": {
                "url": "https://sentinelapi.korenet.cloud",
                "health_path": "/health",
                "timeout": 10,
                "critical": True,
            },
            "paylockx_engine": {
                "url": "https://paylockx.korenet.cloud",
                "health_path": "/api/health",
                "timeout": 10,
                "critical": True,
            },
        }

        self.local_components = {
            "controlcenter_dll": {
                "path": "/home/ubuntu/repos/KoreOps/bin/controlcenter.dll",
                "hash_file": "/home/ubuntu/repos/KoreOps/bin/controlcenter.hash",
                "critical": True,
            },
            "korevault_modules": {
                "path": "/home/ubuntu/repos/KoreVault/modules",
                "critical": True,
            },
            "orchestration_state": {
                "path": "/home/ubuntu/repos/KoreOps/state/orchestration_state.json",
                "critical": False,
            },
        }

        self.health_checks = []
        self.metrics = {
            "total_checks": 0,
            "successful_checks": 0,
            "failed_checks": 0,
            "last_check_time": None,
        }

    async def check_endpoint_health(
        self, name: str, config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check health of a remote endpoint"""
        start_time = datetime.now()

        try:
            url = config["url"] + config.get("health_path", "/")
            timeout = config.get("timeout", 10)

            response = await asyncio.wait_for(
                asyncio.to_thread(requests.get, url, timeout=timeout), timeout=timeout
            )

            response_time = (datetime.now() - start_time).total_seconds()

            health = {
                "name": name,
                "type": "endpoint",
                "url": url,
                "status": (
                    HealthStatus.HEALTHY.value
                    if response.status_code < 400
                    else HealthStatus.UNHEALTHY.value
                ),
                "status_code": response.status_code,
                "response_time_ms": round(response_time * 1000, 2),
                "timestamp": datetime.now().isoformat() + "Z",
                "critical": config.get("critical", False),
            }

            if response.status_code >= 400:
                health["error"] = f"HTTP {response.status_code}"

            return health

        except asyncio.TimeoutError:
            return {
                "name": name,
                "type": "endpoint",
                "url": config["url"],
                "status": HealthStatus.UNHEALTHY.value,
                "error": "Timeout",
                "response_time_ms": (datetime.now() - start_time).total_seconds()
                * 1000,
                "timestamp": datetime.now().isoformat() + "Z",
                "critical": config.get("critical", False),
            }
        except Exception as e:
            return {
                "name": name,
                "type": "endpoint",
                "url": config["url"],
                "status": HealthStatus.UNHEALTHY.value,
                "error": str(e),
                "timestamp": datetime.now().isoformat() + "Z",
                "critical": config.get("critical", False),
            }

    def check_local_component(
        self, name: str, config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check health of a local component"""
        path = Path(config["path"])

        health = {
            "name": name,
            "type": "local_component",
            "path": str(path),
            "status": HealthStatus.HEALTHY.value,
            "timestamp": datetime.now().isoformat() + "Z",
            "critical": config.get("critical", False),
        }

        if not path.exists():
            health["status"] = HealthStatus.UNHEALTHY.value
            health["error"] = "Path does not exist"
            return health

        if path.is_file():
            health["size_bytes"] = path.stat().st_size
            health["modified_at"] = (
                datetime.fromtimestamp(path.stat().st_mtime).isoformat() + "Z"
            )

            if "hash_file" in config:
                hash_file = Path(config["hash_file"])
                if hash_file.exists():
                    with open(path, "rb") as f:
                        current_hash = hashlib.sha256(f.read()).hexdigest()

                    with open(hash_file, "r") as f:
                        expected_hash = f.read().split()[0]

                    health["hash_verified"] = current_hash == expected_hash
                    if not health["hash_verified"]:
                        health["status"] = HealthStatus.DEGRADED.value
                        health["warning"] = "Hash mismatch"

        elif path.is_dir():
            files = list(path.iterdir())
            health["file_count"] = len(files)
            health["total_size_bytes"] = sum(
                f.stat().st_size for f in files if f.is_file()
            )

        return health

    async def run_all_health_checks(self) -> Dict[str, Any]:
        """Run all health checks"""
        print(f"\n{'='*70}")
        print(f"KoreOps Validation Monitor v{self.version}")
        print(f"Starting Health Checks at {datetime.now().isoformat()}")
        print(f"{'='*70}\n")

        results = {
            "timestamp": datetime.now().isoformat() + "Z",
            "endpoints": {},
            "local_components": {},
            "overall_status": HealthStatus.HEALTHY.value,
            "critical_failures": [],
            "warnings": [],
        }

        print("Checking Remote Endpoints...")
        endpoint_tasks = [
            self.check_endpoint_health(name, config)
            for name, config in self.endpoints.items()
        ]
        endpoint_results = await asyncio.gather(*endpoint_tasks, return_exceptions=True)

        for result in endpoint_results:
            if isinstance(result, Exception):
                print(f"✗ Exception during check: {result}")
                continue

            results["endpoints"][result["name"]] = result
            status_symbol = (
                "✓" if result["status"] == HealthStatus.HEALTHY.value else "✗"
            )
            print(f"{status_symbol} {result['name']}: {result['status']}")

            if result["status"] == HealthStatus.UNHEALTHY.value and result.get(
                "critical"
            ):
                results["critical_failures"].append(result["name"])
                results["overall_status"] = HealthStatus.UNHEALTHY.value

        print("\nChecking Local Components...")
        for name, config in self.local_components.items():
            result = self.check_local_component(name, config)
            results["local_components"][name] = result

            status_symbol = (
                "✓"
                if result["status"] == HealthStatus.HEALTHY.value
                else "⚠" if result["status"] == HealthStatus.DEGRADED.value else "✗"
            )
            print(f"{status_symbol} {name}: {result['status']}")

            if result["status"] == HealthStatus.UNHEALTHY.value and result.get(
                "critical"
            ):
                results["critical_failures"].append(name)
                results["overall_status"] = HealthStatus.UNHEALTHY.value
            elif result["status"] == HealthStatus.DEGRADED.value:
                results["warnings"].append(name)
                if results["overall_status"] == HealthStatus.HEALTHY.value:
                    results["overall_status"] = HealthStatus.DEGRADED.value

        self.metrics["total_checks"] += 1
        self.metrics["last_check_time"] = datetime.now().isoformat() + "Z"

        if results["overall_status"] == HealthStatus.HEALTHY.value:
            self.metrics["successful_checks"] += 1
        else:
            self.metrics["failed_checks"] += 1

        self.health_checks.append(results)
        if len(self.health_checks) > 100:
            self.health_checks = self.health_checks[-100:]

        print(f"\n{'='*70}")
        print(f"Overall System Status: {results['overall_status'].upper()}")
        if results["critical_failures"]:
            print(f"Critical Failures: {', '.join(results['critical_failures'])}")
        if results["warnings"]:
            print(f"Warnings: {', '.join(results['warnings'])}")
        print(f"{'='*70}\n")

        self.save_health_report(results)
        self.save_metrics()

        return results

    def validate_system_integrity(self) -> Dict[str, Any]:
        """Validate system integrity"""
        validations = {
            "timestamp": datetime.now().isoformat() + "Z",
            "checks": {},
            "overall_valid": True,
        }

        dll_path = Path("/home/ubuntu/repos/KoreOps/bin/controlcenter.dll")
        hash_path = Path("/home/ubuntu/repos/KoreOps/bin/controlcenter.hash")

        if dll_path.exists() and hash_path.exists():
            with open(dll_path, "rb") as f:
                current_hash = hashlib.sha256(f.read()).hexdigest()

            with open(hash_path, "r") as f:
                expected_hash = f.read().split()[0]

            validations["checks"]["dll_integrity"] = {
                "valid": current_hash == expected_hash,
                "current_hash": current_hash,
                "expected_hash": expected_hash,
            }

            if not validations["checks"]["dll_integrity"]["valid"]:
                validations["overall_valid"] = False
        else:
            validations["checks"]["dll_integrity"] = {
                "valid": False,
                "error": "DLL or hash file missing",
            }
            validations["overall_valid"] = False

        vault_sync_path = Path("/home/ubuntu/repos/KoreVault/modules/controlcenter.dll")
        if vault_sync_path.exists() and dll_path.exists():
            with open(vault_sync_path, "rb") as f:
                vault_hash = hashlib.sha256(f.read()).hexdigest()

            validations["checks"]["vault_sync"] = {
                "valid": vault_hash == current_hash,
                "vault_hash": vault_hash,
                "source_hash": current_hash,
            }

            if not validations["checks"]["vault_sync"]["valid"]:
                validations["overall_valid"] = False
        else:
            validations["checks"]["vault_sync"] = {
                "valid": False,
                "error": "Vault sync path missing",
            }
            validations["overall_valid"] = False

        registry_path = Path("/home/ubuntu/repos/KoreOps/modules/registry.json")
        if registry_path.exists():
            with open(registry_path, "r") as f:
                registry = json.load(f)

            validations["checks"]["module_registry"] = {
                "valid": True,
                "modules_registered": len(registry.get("modules", [])),
                "last_updated": registry.get("last_updated"),
            }
        else:
            validations["checks"]["module_registry"] = {
                "valid": False,
                "error": "Registry not found",
            }
            validations["overall_valid"] = False

        return validations

    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system metrics"""
        recent_checks = self.health_checks[-10:] if self.health_checks else []

        metrics = {
            "timestamp": datetime.now().isoformat() + "Z",
            "lifetime_metrics": self.metrics.copy(),
            "recent_health_checks": len(recent_checks),
            "uptime_percentage": 0.0,
            "average_response_time_ms": 0.0,
        }

        if self.metrics["total_checks"] > 0:
            metrics["uptime_percentage"] = round(
                (self.metrics["successful_checks"] / self.metrics["total_checks"])
                * 100,
                2,
            )

        response_times = []
        for check in recent_checks:
            for endpoint in check.get("endpoints", {}).values():
                if "response_time_ms" in endpoint:
                    response_times.append(endpoint["response_time_ms"])

        if response_times:
            metrics["average_response_time_ms"] = round(
                sum(response_times) / len(response_times), 2
            )

        return metrics

    def save_health_report(self, results: Dict[str, Any]):
        """Save health report to disk"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.metrics_dir / f"health_report_{timestamp}.json"

        with open(report_file, "w") as f:
            json.dump(results, f, indent=2)

        latest_file = self.metrics_dir / "latest_health_report.json"
        with open(latest_file, "w") as f:
            json.dump(results, f, indent=2)

    def save_metrics(self):
        """Save metrics to disk"""
        metrics_file = self.metrics_dir / "system_metrics.json"

        with open(metrics_file, "w") as f:
            json.dump(self.get_system_metrics(), f, indent=2)


async def main():
    monitor = ValidationMonitor()

    results = await monitor.run_all_health_checks()

    print("\nSystem Integrity Validation:")
    print("=" * 70)
    integrity = monitor.validate_system_integrity()
    for check_name, check_result in integrity["checks"].items():
        status = "✓" if check_result["valid"] else "✗"
        print(
            f"{status} {check_name}: {'VALID' if check_result['valid'] else 'INVALID'}"
        )
    print(
        f"\nOverall Integrity: {'VALID' if integrity['overall_valid'] else 'INVALID'}"
    )
    print("=" * 70)

    print("\nSystem Metrics:")
    print("=" * 70)
    metrics = monitor.get_system_metrics()
    print(f"Total Health Checks: {metrics['lifetime_metrics']['total_checks']}")
    print(f"Successful Checks: {metrics['lifetime_metrics']['successful_checks']}")
    print(f"Failed Checks: {metrics['lifetime_metrics']['failed_checks']}")
    print(f"Uptime Percentage: {metrics['uptime_percentage']}%")
    print(f"Avg Response Time: {metrics['average_response_time_ms']}ms")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
